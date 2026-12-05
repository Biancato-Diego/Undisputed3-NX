#include "guest_memory_switch.h"
#include <algorithm>
#include <new>

namespace ufc3::nx {
namespace {
constexpr Result kBadInput = MAKERESULT(Module_Libnx, LibnxError_BadInput);
constexpr Result kNotInitialized = MAKERESULT(Module_Libnx, LibnxError_NotInitialized);
constexpr Result kOutOfMemory = MAKERESULT(Module_Libnx, LibnxError_OutOfMemory);
}
bool GuestMemory::Fail(const char* stage, Result result, bool poison) {
    stage_ = stage;
    result_ = result;
    poisoned_ = poisoned_ || poison;
    return false;
}
bool GuestMemory::Initialize() {
    std::lock_guard<std::mutex> lock(mutex_);
    if (poisoned_) return Fail("mapping requires shutdown after earlier failure", kNotInitialized);
    if (!arena_.Initialize()) return Fail(arena_.stage(), arena_.last_result());
    result_ = 0;
    stage_ = "nine-view address space reserved";
    return true;
}
bool GuestMemory::Commit(uint64_t guest_address, size_t size) {
    std::lock_guard<std::mutex> lock(mutex_);
    if (!arena_.base() || poisoned_) return Fail("guest memory unavailable", kNotInitialized);
    if ((guest_address & 0xfff) || (size & 0xfff)) return Fail("unaligned guest commit", kBadInput);
    const auto canonical = ResolveGuestRange(guest_address, size);
    if (canonical.empty()) return Fail("guest commit crosses or exceeds a view", kBadInput);
    try {
        return CommitCanonical(canonical);
    } catch (const std::bad_alloc&) {
        // Planning and metadata reservation precede kernel operations.
        return Fail("guest commit planning allocation", kOutOfMemory);
    }
}
bool GuestMemory::CommitPhysical(uint32_t physical_address, size_t size) {
    if (physical_address >= 0x20000000 || !size || size > 0x20000000ull - physical_address) {
        std::lock_guard<std::mutex> lock(mutex_);
        return Fail("physical commit exceeds 512 MiB", kBadInput);
    }
    return Commit(0x100000000ull + physical_address, size);
}
bool GuestMemory::CommitCanonical(MemoryRange request) {
    const auto plan = BuildCommitPlan(request, committed_);
    auto next = committed_;
    size_t new_blocks = 0;
    for (const auto& op : plan) {
        if (!op.canonical) continue;
        ++new_blocks;
        const auto position = std::lower_bound(next.begin(), next.end(), op.source,
            [](MemoryRange range, uint64_t begin) { return range.begin < begin; });
        next.insert(position, {op.source, op.source + op.size});
    }
    if (!arena_.PrepareMappings(new_blocks, plan.size() - new_blocks))
        return Fail(arena_.stage(), arena_.last_result());
    // All metadata allocations are complete before kernel state is changed.
    // Publish the complete range list only after every mapping succeeds.
    for (const auto& op : plan) {
        const bool ok = op.canonical ? arena_.Commit(op.source, op.size)
                                     : arena_.Alias(op.destination, op.source, op.size);
        if (!ok) return Fail(arena_.stage(), arena_.last_result(), true);
    }
    committed_.swap(next);
    result_ = 0;
    stage_ = "guest pages and aliases committed RW";
    return true;
}
bool GuestMemory::Shutdown() {
    std::lock_guard<std::mutex> lock(mutex_);
    if (!arena_.Shutdown()) return Fail(arena_.stage(), arena_.last_result(), true);
    committed_.clear();
    poisoned_ = false;
    result_ = 0;
    stage_ = "released";
    return true;
}
} // namespace ufc3::nx
