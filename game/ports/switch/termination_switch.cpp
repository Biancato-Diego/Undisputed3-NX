// Record process-wide stops before forwarding their original implementation.
// No exit status, break reason, payload or termination behavior is replaced.
#include <switch.h>
#include "fault_report_switch.h"
namespace ufc3::nx {
void RecordNativeAssertion(const char*, int, const char*, const char*, uintptr_t) noexcept;
}

extern "C" {
[[noreturn]] void __real_svcExitProcess();
[[noreturn]] void __real_abort();
[[noreturn]] void __real___assert_func(const char*, int, const char*, const char*);
[[noreturn]] void __real_diagAbortWithResult(Result);
Result __real_svcBreak(u32, uintptr_t, uintptr_t);

[[noreturn]] void __wrap_svcExitProcess() {
    ufc3::nx::RecordNativeTermination("svcExitProcess", 0,
        reinterpret_cast<uintptr_t>(__builtin_extract_return_addr(__builtin_return_address(0))));
    __real_svcExitProcess();
}
[[noreturn]] void __wrap_abort() {
    ufc3::nx::RecordNativeTermination("abort", 0,
        reinterpret_cast<uintptr_t>(__builtin_extract_return_addr(__builtin_return_address(0))));
    __real_abort();
}
[[noreturn]] void __wrap___assert_func(const char* file, int line, const char* function, const char* expression) {
    ufc3::nx::RecordNativeAssertion(file, line, function, expression,
        reinterpret_cast<uintptr_t>(__builtin_extract_return_addr(__builtin_return_address(0))));
    __real___assert_func(file, line, function, expression);
}
[[noreturn]] void __wrap_diagAbortWithResult(Result result) {
    ufc3::nx::RecordNativeTermination("diagAbortWithResult", result,
        reinterpret_cast<uintptr_t>(__builtin_extract_return_addr(__builtin_return_address(0))));
    __real_diagAbortWithResult(result);
}
Result __wrap_svcBreak(u32 reason, uintptr_t address, uintptr_t size) {
    if (!(reason & BreakReason_NotificationOnlyFlag))
        ufc3::nx::RecordNativeTermination("svcBreak", reason,
            reinterpret_cast<uintptr_t>(__builtin_extract_return_addr(__builtin_return_address(0))), address, size);
    return __real_svcBreak(reason, address, size);
}
}
