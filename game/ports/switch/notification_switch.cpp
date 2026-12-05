#include <rex/hook.h>
#include <rex/kernel/xam/private.h>
#include <rex/system/kernel_state.h>
#include <rex/system/xnotifylistener.h>
#include <rex/thread/mutex.h>
#include <rex/types.h>
#include <algorithm>

namespace rex::kernel::xam {
using namespace rex::system;

u32 XamNotifyCreateListener_entry(u64 mask, u32 max_version) {
    auto listener = object_ref<XNotifyListener>(new XNotifyListener(REX_KERNEL_STATE()));
    // Match the SDK's supported notification versions without an assertion
    // before its clamp. The title wrapper requests version 8.
    listener->Initialize(mask, std::min(uint32_t(max_version), 10u));
    return listener->handle();
}

static bool WritableNotificationOutput(mapped_u32 output) {
    const uint32_t address = output.guest_address();
    if (!address || (address & 3) || address > UINT32_MAX - 3) return false;
    auto* heap = REX_KERNEL_MEMORY()->LookupHeap(address);
    return heap && heap->QueryRangeAccess(address, address + 3) == memory::PageAccess::kReadWrite;
}

u32 XNotifyGetNext_entry(u32 handle, u32 match_id, mapped_u32 id_ptr, mapped_u32 param_ptr) {
    if (!WritableNotificationOutput(id_ptr) || (param_ptr && !WritableNotificationOutput(param_ptr))) return 0;
    uint32_t id = match_id;
    uint32_t data = 0;
    bool dequeued = false;
    auto listener = REX_KERNEL_OBJECTS()->LookupObject<XNotifyListener>(handle);
    if (listener) {
        dequeued = match_id ? listener->DequeueNotification(id, &data) : listener->DequeueNotification(&id, &data);
    }
    *id_ptr = dequeued ? id : 0;
    if (param_ptr) *param_ptr = dequeued ? data : 0;
    return dequeued ? 1 : 0;
}
}

REX_EXPORT(__imp__XamNotifyCreateListener, rex::kernel::xam::XamNotifyCreateListener_entry)
REX_EXPORT(__imp__XNotifyGetNext, rex::kernel::xam::XNotifyGetNext_entry)
