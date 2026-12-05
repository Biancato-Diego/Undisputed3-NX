#include "sdk_memory_bridge.h"
#include "guest_memory_switch.h"
#include <cstdio>
#include <memory>
#include <mutex>
#include <new>
#include <rex/logging.h>

namespace rex::memory {
namespace {
std::recursive_mutex mapping_mutex;
std::unique_ptr<ufc3::nx::GuestMemory> guest_mapping;
FileMappingHandle HandleOfMapping() {
    return guest_mapping ? reinterpret_cast<FileMappingHandle>(guest_mapping.get()) : kFileMappingHandleInvalid;
}
bool InMapping(void* address, size_t length) {
    if (!guest_mapping || !length) return false;
    const auto addr = reinterpret_cast<uintptr_t>(address);
    const auto base = reinterpret_cast<uintptr_t>(guest_mapping->base());
    return base && addr >= base && addr - base < ufc3::nx::AliasArena::kSize &&
           length <= ufc3::nx::AliasArena::kSize - (addr - base);
}
}
namespace nx {
uint8_t* MappingBase(FileMappingHandle handle) {
    std::lock_guard<std::recursive_mutex> lock(mapping_mutex);
    return handle == HandleOfMapping() && guest_mapping ? guest_mapping->base() : nullptr;
}
bool ReleaseMappingPages(FileMappingHandle handle) {
    std::lock_guard<std::recursive_mutex> lock(mapping_mutex);
    return handle == HandleOfMapping() && guest_mapping && guest_mapping->Shutdown();
}
bool IsGuestReservation(void* address, size_t length) {
    std::lock_guard<std::recursive_mutex> lock(mapping_mutex);
    return InMapping(address, length);
}
}

FileMappingHandle CreateFileMappingHandle(const std::filesystem::path&, size_t length,
                                          PageAccess access, bool commit) {
    std::lock_guard<std::recursive_mutex> lock(mapping_mutex);
    // This port implements the SDK's anonymous guest arena, not arbitrary
    // executable mappings or filesystem-backed mmap.
    if (guest_mapping || length != ufc3::nx::AliasArena::kSize || commit || access != PageAccess::kReadWrite)
        return kFileMappingHandleInvalid;
    try {
        auto mapping = std::make_unique<ufc3::nx::GuestMemory>();
        if (!mapping->Initialize()) {
            std::fprintf(stderr, "Horizon guest arena: %s (0x%08X)\n", mapping->stage(), mapping->last_result());
            return kFileMappingHandleInvalid;
        }
        guest_mapping = std::move(mapping);
        return HandleOfMapping();
    } catch (const std::bad_alloc&) {
        return kFileMappingHandleInvalid;
    }
}
void CloseFileMappingHandle(FileMappingHandle handle, const std::filesystem::path&) {
    std::lock_guard<std::recursive_mutex> lock(mapping_mutex);
    if (!guest_mapping || handle != HandleOfMapping()) return;
    // The owner releases all overlapping views as one allocation graph.
    guest_mapping.reset();
}
void* AllocFixed(void* address, size_t length, AllocationType type, PageAccess access) {
    std::lock_guard<std::recursive_mutex> lock(mapping_mutex);
    if (!InMapping(address, length) || type != AllocationType::kCommit) return nullptr;
    if (access == PageAccess::kExecuteReadOnly || access == PageAccess::kExecuteReadWrite) return nullptr;
    const auto offset = reinterpret_cast<uintptr_t>(address) - reinterpret_cast<uintptr_t>(guest_mapping->base());
    if (!guest_mapping->Commit(offset, length)) {
        REXLOG_ERROR("Horizon guest commit failed: offset={:X} size={:X} stage={} result={:08X} backing={}",
                     offset, length, guest_mapping->stage(), guest_mapping->last_result(), guest_mapping->committed_bytes());
        return nullptr;
    }
    if (!Protect(address, length, access)) {
        REXLOG_ERROR("Horizon guest commit protection failed: offset={:X} size={:X} access={} backing={}",
                     offset, length, unsigned(access), guest_mapping->committed_bytes());
        return nullptr;
    }
    return address;
}
} // namespace rex::memory
