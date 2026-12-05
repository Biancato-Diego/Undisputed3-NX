// Horizon memory queries/protection. Sparse allocation and aliased mappings
// still need a separate implementation; no fake allocation stubs are provided.
#include <switch.h>
#include <limits>
#include <new>
#include <vector>
#include <rex/logging.h>
#include <rex/memory/utils.h>
#include "sdk_memory_bridge.h"

namespace rex::memory {
size_t page_size() { return 0x1000; }
size_t allocation_granularity() { return page_size(); }
bool IsWritableExecutableMemorySupported() { return false; }

bool QueryProtect(void* base_address, size_t& length, PageAccess& access_out) {
    length = 0;
    access_out = PageAccess::kNoAccess;
    const auto address = reinterpret_cast<uintptr_t>(base_address);
    MemoryInfo info{};
    u32 page_info = 0;
    if (R_FAILED(svcQueryMemory(&info, &page_info, address)) ||
        (info.type & 0xff) == MemType_Unmapped ||
        (info.type & 0xff) == MemType_Reserved || address < info.addr ||
        address - info.addr >= info.size) return false;
    length = static_cast<size_t>(info.size - (address - info.addr));
    if ((info.perm & Perm_Rx) == Perm_Rx)
        access_out = (info.perm & Perm_W) ? PageAccess::kExecuteReadWrite : PageAccess::kExecuteReadOnly;
    else if ((info.perm & Perm_Rw) == Perm_Rw) access_out = PageAccess::kReadWrite;
    else if (info.perm & Perm_R) access_out = PageAccess::kReadOnly;
    return true;
}

bool Protect(void* base_address, size_t length, PageAccess access, PageAccess* old_access) {
    if (!length) return false;
    u32 permission;
    switch (access) {
        case PageAccess::kNoAccess: permission = Perm_None; break;
        case PageAccess::kReadOnly: permission = Perm_R; break;
        case PageAccess::kReadWrite: permission = Perm_Rw; break;
        // svcSetMemoryPermission cannot add execute permission.
        default: return false;
    }
    const auto address = reinterpret_cast<uintptr_t>(base_address);
    constexpr uintptr_t mask = 0xfff;
    if (length > std::numeric_limits<uintptr_t>::max() - address ||
        address + length > std::numeric_limits<uintptr_t>::max() - mask) return false;
    const uintptr_t begin = address & ~mask, end = (address + length + mask) & ~mask;
    size_t old_length;
    PageAccess previous;
    if (old_access && !QueryProtect(reinterpret_cast<void*>(begin), old_length, previous)) return false;
    struct Change { uintptr_t address; size_t size; u32 previous; };
    std::vector<Change> changes;
    try {
        // Validate the complete range before changing anything. A released
        // stack retains None/RW/None guard regions. Horizon requires uniform
        // old state/permission/attributes for each SetMemoryPermission call,
        // so a single call across that entire stack fails.
        for (uintptr_t cursor = begin; cursor < end;) {
            MemoryInfo info{};
            u32 page_info = 0;
            if (R_FAILED(svcQueryMemory(&info, &page_info, cursor)) || cursor < info.addr ||
                cursor - info.addr >= info.size) return false;
            const auto type = info.type & 0xff;
            const bool unmapped = type == MemType_Unmapped;
            if (type == MemType_Reserved || (unmapped && !(permission == Perm_None && nx::IsGuestReservation(
                    reinterpret_cast<void*>(cursor), end - cursor)))) return false;
            const auto available = info.size - (cursor - info.addr);
            const size_t size = available < end - cursor ? available : end - cursor;
            const u32 previous_permission = info.perm & (Perm_R | Perm_W | Perm_X);
            if (previous_permission != permission) {
                if (previous_permission & Perm_X) return false;
                changes.push_back({cursor, size, previous_permission});
            }
            cursor += size;
        }
    } catch (const std::bad_alloc&) { return false; }
    // Preserve already-correct SharedCode views without issuing an invalid
    // reprotection call. Only homogeneous regions needing a change reach SVC.
    for (size_t i = 0; i < changes.size(); ++i) {
        const auto& change = changes[i];
        if (R_SUCCEEDED(svcSetMemoryPermission(reinterpret_cast<void*>(change.address), change.size, permission))) continue;
        while (i) {
            const auto& restore = changes[--i];
            if (R_FAILED(svcSetMemoryPermission(reinterpret_cast<void*>(restore.address), restore.size, restore.previous))) {
                REXLOG_ERROR("Horizon protection rollback failed at {:016X}; stopping with inconsistent host permissions", restore.address);
                rex::FlushLogging(); svcExitProcess();
            }
        }
        return false;
    }
    if (old_access) *old_access = previous;
    return true;
}
} // namespace rex::memory
