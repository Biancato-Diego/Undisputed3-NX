/**
 * Xenia : Xbox 360 Emulator Research Project
 * Copyright 2022 Ben Vanik. All rights reserved.
 * Released under the BSD license - see the SDK LICENSE.
 * Adapted from ReXGlue xbox XAM messaging for Horizon.
 */
#include <rex/kernel/xam/private.h>
#include <rex/hook.h>
#include <rex/system/kernel_state.h>
#include <rex/system/xam/app_manager.h>
#include <rex/system/xthread.h>
#include <rex/logging.h>
#include <rex/memory.h>
#include "local_game_context.inc"
#include <cstring>
#include <atomic>

namespace rex::kernel::xam {
static ufc3::nx::xgi::Store local_context;
static X_HRESULT DispatchLocalOrSdk(uint32_t app,uint32_t message,uint32_t buffer,uint32_t length) {
    if (app!=0xFB || (message!=0xB0006 && message!=0xB0007))
        return REX_KERNEL_STATE()->app_manager()->DispatchMessageAsync(app,message,buffer,length);
    auto* memory=REX_KERNEL_STATE()->memory();
    auto read=[&](uint32_t address,void* target,uint32_t count) {
        auto* heap=memory->LookupHeap(address);
        if (!heap || heap!=memory->LookupHeap(address+count-1) ||
            heap->QueryRangeAccess(address,address+count-1)==rex::memory::PageAccess::kNoAccess) return false;
        std::memcpy(target,memory->TranslateVirtual(address),count);return true;
    };
    const auto result=local_context.Dispatch(message,buffer,length,read);
    static std::atomic<uint32_t> logged{0};
    if (logged.fetch_add(1,std::memory_order_relaxed)<4)
        REXKRNL_INFO("Local XGI context/property stored: message={:08X} result={:08X}",message,result);
    return result;
}
u32 XMsgInProcessCall_entry(u32 app, u32 message, u32 arg1, u32 arg2) {
    const auto result = (app==0xFB && (message==0xB0006 || message==0xB0007))
        ? DispatchLocalOrSdk(app,message,arg1,arg2)
        : REX_KERNEL_STATE()->app_manager()->DispatchMessageSync(app, message, arg1, arg2);
    if (result == X_E_NOTFOUND)
        REXKRNL_WARN("XMsgInProcessCall: app {:08X} unavailable for message {:08X}; returning {:08X}",
                     uint32_t(app), uint32_t(message), uint32_t(result));
    return result;
}

// Keep the SDK's missing-app translation, last-error and immediate
// OVERLAPPED completion semantics. Missing services never become successes.
static X_HRESULT StartMessageIO(uint32_t app, uint32_t message, uint32_t overlapped,
                               uint32_t buffer, uint32_t length) {
    auto result = DispatchLocalOrSdk(app, message, buffer, length);
    if (result == X_E_NOTFOUND) {
        REXKRNL_WARN("XMsgStartIORequest: app {:08X} unavailable for message {:08X}", app, message);
        result = X_E_INVALIDARG;
        rex::system::XThread::SetLastError(X_ERROR_NOT_FOUND);
    }
    if (overlapped) {
        REX_KERNEL_STATE()->CompleteOverlappedImmediate(overlapped, result);
        result = X_ERROR_IO_PENDING;
    }
    if (result == X_ERROR_SUCCESS || result == X_ERROR_IO_PENDING)
        rex::system::XThread::SetLastError(0);
    return result;
}
u32 XMsgStartIORequest_entry(u32 app, u32 message, mapped_void overlapped, u32 buffer, u32 length) {
    return StartMessageIO(app, message, overlapped.guest_address(), buffer, length);
}
u32 XMsgStartIORequestEx_entry(u32 app, u32 message, mapped_void overlapped, u32 buffer, u32 length, u32 extension) {
    // The opaque extension has no native implementation yet. Reject it
    // before dispatching or completing any request rather than ignoring it.
    if (extension) return 0x80004001u; // E_NOTIMPL
    return StartMessageIO(app, message, overlapped.guest_address(), buffer, length);
}
}
REX_EXPORT(__imp__XMsgInProcessCall, rex::kernel::xam::XMsgInProcessCall_entry)
REX_EXPORT(__imp__XMsgStartIORequest, rex::kernel::xam::XMsgStartIORequest_entry)
REX_EXPORT(__imp__XMsgStartIORequestEx, rex::kernel::xam::XMsgStartIORequestEx_entry)
