#include "alias_arena_switch.h"
#include <cstdlib>
#include <cstring>
#include <malloc.h>
#include <new>

namespace ufc3::nx {
namespace {
constexpr Result kBadInput = MAKERESULT(Module_Libnx, LibnxError_BadInput);
constexpr Result kOutOfMemory = MAKERESULT(Module_Libnx, LibnxError_OutOfMemory);
constexpr Result kNotInitialized = MAKERESULT(Module_Libnx, LibnxError_NotInitialized);
bool Overlaps(uint64_t a, size_t as, uint64_t b, size_t bs) {
    return a < b + bs && b < a + as;
}
}

bool AliasArena::Fail(const char* stage, Result result) {
    stage_ = stage;
    result_ = result;
    return false;
}
AliasArena::~AliasArena() {
    // Never hand locked backing pages back to malloc or unload the NRO while
    // kernel aliases survive. Process exit releases them if cleanup fails.
    if (!Shutdown()) svcExitProcess();
}
bool AliasArena::Initialize() {
    if (base_) return true;
    process_ = envGetOwnProcessHandle();
    if (process_ == INVALID_HANDLE || process_ == CUR_PROCESS_HANDLE)
        return Fail("real process handle unavailable", kNotInitialized);
    for (unsigned svc : {0x73u, 0x74u, 0x75u, 0x77u, 0x78u})
        if (!envIsSyscallHinted(svc)) return Fail("mapping syscall not available", kNotInitialized);
    virtmemLock();
    auto* candidate = static_cast<uint8_t*>(virtmemFindCodeMemory(kSize, 0x1000));
    if (candidate) reservation_ = virtmemAddReservation(candidate, kSize);
    if (reservation_) base_ = candidate;
    virtmemUnlock();
    if (!base_) return Fail("reserve 4.5 GiB address space", kOutOfMemory);
    stage_ = "reserved";
    result_ = 0;
    return true;
}
bool AliasArena::FreeRange(uint64_t offset, size_t size) const {
    if (!ValidRange(offset, size)) return false;
    for (const auto& b : blocks_)
        if (Overlaps(offset, size, b.offset, b.size)) return false;
    for (const auto& v : views_)
        if (Overlaps(offset, size, v.destination, v.size)) return false;
    return true;
}
bool AliasArena::PrepareMappings(size_t additional_blocks, size_t additional_views) {
    if (additional_blocks > blocks_.max_size() - blocks_.size() ||
        additional_views > views_.max_size() - views_.size())
        return Fail("mapping metadata limit", kBadInput);
    try {
        blocks_.reserve(blocks_.size() + additional_blocks);
        views_.reserve(views_.size() + additional_views);
    } catch (const std::bad_alloc&) {
        return Fail("mapping metadata allocation", kOutOfMemory);
    }
    return true;
}
bool AliasArena::Commit(uint64_t offset, size_t size) {
    if (!base_) return Fail("commit without arena", kNotInitialized);
    if (!FreeRange(offset, size)) return Fail("invalid or overlapping commit", kBadInput);
    if (committed_ > backing_budget_ || size > backing_budget_ - committed_)
        return Fail("canonical backing budget", kOutOfMemory);
    // Allocate metadata before creating kernel resources, so a vector allocation
    // failure cannot leave an untracked mapping behind.
    blocks_.push_back({offset, size, nullptr, false});
    void* backing = memalign(0x1000, size);
    if (!backing) { blocks_.pop_back(); return Fail("allocate canonical backing", kOutOfMemory); }
    blocks_.back().backing = backing;
    std::memset(backing, 0, size);
    const auto target = reinterpret_cast<uint64_t>(base_ + offset);
    Result rc = svcMapProcessCodeMemory(process_, target, reinterpret_cast<uint64_t>(backing), size);
    if (R_FAILED(rc)) { std::free(backing); blocks_.pop_back(); return Fail("map canonical code alias", rc); }
    blocks_.back().mapped = true;
    committed_ += size;
    // Converts the alias to mutable code data. That state can be the source
    // of MapProcessMemory, unlike an ordinary malloc/heap allocation.
    rc = svcSetProcessMemoryPermission(process_, target, size, Perm_Rw);
    if (R_FAILED(rc)) return Fail("set canonical alias RW", rc);
    stage_ = "canonical pages mapped";
    result_ = 0;
    return true;
}
bool AliasArena::Alias(uint64_t destination, uint64_t source, size_t size) {
    if (!base_) return Fail("alias without arena", kNotInitialized);
    if (!FreeRange(destination, size) || !ValidRange(source, size))
        return Fail("invalid or overlapping alias", kBadInput);
    bool canonical = false;
    for (const auto& b : blocks_)
        if (source >= b.offset && source - b.offset < b.size &&
            size <= b.size - (source - b.offset)) { canonical = true; break; }
    if (!canonical) return Fail("alias source is not committed canonical memory", kBadInput);
    const auto target = base_ + destination;
    views_.push_back({destination, source, size});
    Result rc = svcMapProcessMemory(target, process_, reinterpret_cast<uint64_t>(base_ + source), size);
    if (R_FAILED(rc)) { views_.pop_back(); return Fail("map shared RW alias", rc); }
    stage_ = "RW alias mapped";
    result_ = 0;
    return true;
}
bool AliasArena::Shutdown() {
    // Reverse dependency order: shared aliases, canonical aliases, heap, reservation.
    while (!views_.empty()) {
        const auto& v = views_.back();
        Result rc = svcUnmapProcessMemory(base_ + v.destination, process_,
            reinterpret_cast<uint64_t>(base_ + v.source), v.size);
        if (R_FAILED(rc)) return Fail("unmap shared alias", rc);
        views_.pop_back();
    }
    while (!blocks_.empty()) {
        const auto& b = blocks_.back();
        if (b.mapped) {
            Result rc = svcUnmapProcessCodeMemory(process_, reinterpret_cast<uint64_t>(base_ + b.offset),
                reinterpret_cast<uint64_t>(b.backing), b.size);
            if (R_FAILED(rc)) return Fail("unmap canonical alias", rc);
            committed_ -= b.size;
        }
        std::free(b.backing);
        blocks_.pop_back();
    }
    if (reservation_) {
        virtmemLock();
        virtmemRemoveReservation(reservation_);
        virtmemUnlock();
        reservation_ = nullptr;
    }
    base_ = nullptr;
    stage_ = "released";
    result_ = 0;
    return true;
}
} // namespace ufc3::nx
