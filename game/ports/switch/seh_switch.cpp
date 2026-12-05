// Software SEH state and native fault capture. This deliberately does not
// throw across Horizon's kernel exception frame or claim hardware unwinding.
#include <rex/platform/exceptions.h>
#include <rex/exception_handler.h>
#include <rex/logging.h>

namespace rex::platform {
namespace {
thread_local SehThreadState state;
thread_local bool active = false;
bool CaptureFault(arch::Exception* exception, void*) {
    if (!active) return false;
    if (exception->code() == arch::Exception::Code::kAccessViolation) {
        state.code = SehException::ACCESS_VIOLATION;
        state.info[0] = exception->access_violation_operation() == arch::Exception::AccessViolationOperation::kWrite;
        state.info[1] = exception->fault_address();
    } else if (exception->code() == arch::Exception::Code::kIllegalInstruction) {
        state.code = SehException::ILLEGAL_INSTRUCTION;
        state.info[0] = 0; state.info[1] = exception->pc();
    }
    // Other installed handlers, including MMIO, may recover the fault.
    // An unhandled hardware fault still follows the native fatal path.
    return false;
}
}
SehThreadState& seh_thread_state() { return state; }
bool& seh_active() { return active; }
int seh_filter(u32 code, void*) { state.code = code; return 0; }
[[noreturn]] void seh_rethrow() {
    throw SehException(static_cast<SehException::Code>(state.code), state.info[1]);
}
void seh_initialize() {
    if (g_seh_initialized.exchange(true)) return;
    arch::ExceptionHandler::Install(CaptureFault, nullptr);
    REXLOG_WARN("Horizon SEH fault capture active; hardware-fault unwinding remains unsupported");
}
}
