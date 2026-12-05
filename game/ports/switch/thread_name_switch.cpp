#include "startup_gate.h"
#include <rex/hook.h>
#include <rex/kernel/xboxkrnl/private.h>
#include <rex/logging.h>
#include <rex/system/kernel_state.h>
#include <rex/system/thread_state.h>
#include <rex/system/xexception.h>
#include <rex/system/xthread.h>
#include <algorithm>

namespace rex::kernel::xboxkrnl {
using system::X_EXCEPTION_RECORD;
namespace {
bool Readable(uint32_t address, size_t length) {
    if (!address || !length || length - 1 > UINT32_MAX - address) return false;
    auto* heap = REX_KERNEL_MEMORY()->LookupHeap(address);
    return heap && heap->QueryRangeAccess(address, address + length - 1) != memory::PageAccess::kNoAccess;
}
}
void RtlRaiseException_entry(ppc_ptr_t<X_EXCEPTION_RECORD> record) {
    constexpr size_t kThreadNameRecordSize = offsetof(X_EXCEPTION_RECORD, exception_information) + 4 * sizeof(uint32_t);
    const bool readable = Readable(record.guest_address(), kThreadNameRecordSize);
    const uint32_t code = readable ? uint32_t(record->code) : 0;
    if (code != 0x406D1388 || record->exception_flags != 0 || record->number_parameters != 4 ||
        record->exception_information[0] != 0x1000 || record->exception_information[3] != 0) {
        REXKRNL_ERROR("RtlRaiseException: unhandled guest record at {:08X}, code {:08X}",
                      record.guest_address(), code);
        ufc3::nx::UnsupportedGuestImport("__imp__RtlRaiseException", *runtime::current_ppc_context());
    }

    const uint32_t name_address = record->exception_information[1];
    const uint32_t id = record->exception_information[2];
    auto thread = id == UINT32_MAX ? system::retain_object(system::XThread::GetCurrentThread())
                                   : REX_KERNEL_STATE()->GetThreadByID(id);
    if (!thread || !name_address) return;
    char name[64]{};
    for (size_t read = 0; read + 1 < sizeof(name);) {
        if (read > UINT32_MAX - name_address) return;
        const uint32_t address = name_address + read;
        const size_t count = std::min<size_t>(0x1000 - (address & 0xFFF), sizeof(name) - 1 - read);
        if (!Readable(address, count)) return;
        const auto* source = REX_KERNEL_MEMORY()->TranslateVirtual<const uint8_t*>(address);
        for (size_t i = 0; i < count; ++i) {
            const uint8_t byte = source[i];
            if (!byte) {
                thread->set_name(name);
                REXKRNL_INFO("Guest thread {} named '{}'", thread->thread_id(), name);
                return;
            }
            name[read++] = byte >= 32 && byte < 127 ? static_cast<char>(byte) : '?';
        }
    }
    thread->set_name(name);
    REXKRNL_INFO("Guest thread {} named '{}'", thread->thread_id(), name);
}
}

REX_EXPORT(__imp__RtlRaiseException, rex::kernel::xboxkrnl::RtlRaiseException_entry)
