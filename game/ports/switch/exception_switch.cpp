#include <switch.h>
#include <rex/exception_handler.h>
#include <array>
#include <atomic>
#include <cstddef>
#include <cstdlib>
#include <cstring>
#include <mutex>
#include <malloc.h>
#include <rex/ppc/context.h>
#include <rex/logging.h>
#include "fault_report_switch.h"
extern "C" void Ufc3AudioObserveImport(const char*,uint32_t,uint32_t,uint32_t);

// The raw entry retains the kernel's exception frame until dispatch completes.
// Horizon serializes user exceptions per process, so this fixed storage has a
// single owner. Registration changes require quiescent runtime setup/teardown.
struct NxExceptionState {
    ThreadExceptionFrameA64* frame;
    uint64_t description;
    rex::arch::HostThreadContext context;
};
static_assert(offsetof(NxExceptionState, context) == 16);
static_assert(offsetof(NxExceptionState, context.x) == 16);
static_assert(offsetof(NxExceptionState, context.x) + 29 * 8 == 248);
static_assert(offsetof(NxExceptionState, context.fpsr) == 288);
static_assert(offsetof(NxExceptionState, context.fpcr) == 292);
static_assert(offsetof(NxExceptionState, context.v) == 304);
static_assert(sizeof(NxExceptionState) == 816);
extern "C" {
alignas(16) NxExceptionState ufc3_exception_state{};
alignas(16) uint8_t ufc3_exception_stack[65536];
void _start();
}

namespace {
// __start__ is SHN_ABS=0 in switch.ld and folds to literal zero under PIE.
// _start is a real text symbol at module offset zero; its address relocates.
uintptr_t ModuleBase() noexcept { return reinterpret_cast<uintptr_t>(&_start); }
// This path does not allocate or enter the normal logger/stdio locks. Keep an
// ordinary BSS IPC buffer and an already-open file: guest aliases cannot be
// passed to fs IPC. Filesystem failure may still prevent an emergency write.
FsFile fault_file{};
bool fault_file_ready = false;
std::atomic_flag fault_writing = ATOMIC_FLAG_INIT;
alignas(4096) char fault_text[8192];
struct Breadcrumb {
    char name[96]{};
    uint32_t lr = 0, stack = 0, r3 = 0, r4 = 0, r13 = 0;
};
thread_local Breadcrumb breadcrumb;
struct BlockedImport {
    Breadcrumb call;
    uint32_t r5 = 0, r6 = 0, r7 = 0, r8 = 0;
};
thread_local BlockedImport blocked_import;
// Protected by fault_writing. Keep a deep copy so a stop inside a handler
// retains the original fault rather than only the handler's stop address.
NxExceptionState pending_fault{};
ThreadExceptionFrameA64 pending_frame{};
Breadcrumb pending_breadcrumb{};
bool fault_pending = false, terminal_recorded = false;
std::atomic<bool> title_phase{false};
std::atomic<uint32_t> observer_writes{0}, observer_write_error{0};
struct Text {
    size_t used = 0;
    Text() { std::memset(fault_text, ' ', sizeof(fault_text)); }
    void append(const char* value) {
        while (*value && used + 1 < sizeof(fault_text)) fault_text[used++] = *value++;
    }
    void hex(const char* label, uint64_t value) {
        append(label); append("0x");
        for (int shift = 60; shift >= 0 && used + 1 < sizeof(fault_text); shift -= 4)
            fault_text[used++] = "0123456789ABCDEF"[(value >> shift) & 15];
        append("\n");
    }
    bool save() {
        fault_text[sizeof(fault_text) - 1] = '\n';
        const Result rc = fsFileWrite(&fault_file, 0, fault_text, sizeof(fault_text), FsWriteOption_Flush);
        observer_write_error.store(rc, std::memory_order_relaxed);
        if (R_SUCCEEDED(rc)) observer_writes.fetch_add(1, std::memory_order_relaxed);
        return R_SUCCEEDED(rc);
    }
};
void FormatBreadcrumb(Text& text, const Breadcrumb& crumb) {
    text.append("Last selected import on this thread (earlier than event):\n");
    text.append(crumb.name[0] ? crumb.name : "<none>"); text.append("\n");
    text.hex("guest_lr_at_import=", crumb.lr);
    text.hex("guest_r1_at_import=", crumb.stack);
    text.hex("guest_r3_at_import=", crumb.r3);
    text.hex("guest_r4_at_import=", crumb.r4);
    text.hex("guest_r13_at_import=", crumb.r13);
}
void FormatBlockedImport(Text& text, const BlockedImport& entry) {
    const auto& call = entry.call;
    if (!call.name[0]) return;
    text.append("blocked_import="); text.append(call.name); text.append("\n");
    text.hex("blocked_guest_lr=", call.lr);
    text.hex("blocked_guest_r1=", call.stack);
    text.hex("blocked_guest_r3=", call.r3);
    text.hex("blocked_guest_r4=", call.r4);
    text.hex("blocked_guest_r5=", entry.r5);
    text.hex("blocked_guest_r6=", entry.r6);
    text.hex("blocked_guest_r7=", entry.r7);
    text.hex("blocked_guest_r8=", entry.r8);
    text.hex("blocked_guest_r13=", call.r13);
}
void FormatHeader(Text& text, const char* event) {
    text.append("UFC3 native runtime 0.136.0 - "); text.append(event); text.append("\n");
    text.append(title_phase.load(std::memory_order_relaxed) ? "phase=original_title\n" : "phase=preflight\n");
}
void FormatAssertionDetails(Text& text, const char* file, int line,
                            const char* function, const char* expression) {
    text.append("assert_file="); text.append(file ? file : "<none>"); text.append("\n");
    text.hex("assert_line=", uint32_t(line));
    text.append("assert_function="); text.append(function ? function : "<none>"); text.append("\n");
    text.append("assert_expression="); text.append(expression ? expression : "<none>"); text.append("\n");
}
void FormatFault(Text& text, const NxExceptionState& state, const char* event, const Breadcrumb& crumb) {
    const auto& frame = *state.frame;
    const auto image_base = ModuleBase();
    FormatHeader(text, event);
    text.hex("description=", state.description);
    text.hex("nro_base=", image_base);
    text.hex("pc=", frame.elr_el1);
    text.hex("pc_minus_nro_base=", frame.elr_el1 - image_base);
    text.hex("lr=", frame.lr);
    text.hex("lr_minus_nro_base=", frame.lr - image_base);
    text.hex("sp=", frame.sp);
    text.hex("far=", frame.far);
    text.hex("esr=", frame.esr);
    text.hex("pstate=", frame.pstate);
    for (unsigned i = 0; i < 31; ++i) {
        char label[] = "x00=";
        label[1] = '0' + i / 10; label[2] = '0' + i % 10;
        text.hex(label, state.context.x[i]);
    }
    FormatBreadcrumb(text, crumb);
    text.append("Recovery is confirmed only by RECOVERED state; no hardware exception unwinding.\n");
}
void BeginFault(const NxExceptionState& state) noexcept {
    if (fault_file_ready && !fault_writing.test_and_set(std::memory_order_acquire)) {
        if (!terminal_recorded) {
            pending_fault = state;
            pending_frame = *state.frame;
            pending_fault.frame = &pending_frame;
            pending_breadcrumb = breadcrumb;
            fault_pending = true;
            Text text;
            FormatFault(text, pending_fault, "EXCEPTION DISPATCH STARTED", pending_breadcrumb);
            text.save();
        }
        fault_writing.clear(std::memory_order_release);
    }
}
bool FinishFault(bool recovered) noexcept {
    if (fault_file_ready && !fault_writing.test_and_set(std::memory_order_acquire)) {
        if (!terminal_recorded && fault_pending) {
            Text text;
            FormatFault(text, pending_fault, recovered ? "RECOVERED NATIVE EXCEPTION" : "UNHANDLED NATIVE FAULT", pending_breadcrumb);
            text.save();
            fault_pending = !recovered;
        }
        fault_writing.clear(std::memory_order_release);
    }
    return recovered;
}
using Handler = rex::arch::ExceptionHandler::Handler;
struct Slot {
    std::atomic<Handler> function{nullptr};
    std::atomic<void*> data{nullptr};
    std::atomic<uint64_t> order{0};
};
std::array<Slot, 16> slots;
std::mutex registration_mutex;
uint64_t next_order = 1;
static_assert(std::atomic<Handler>::is_always_lock_free);
static_assert(std::atomic<void*>::is_always_lock_free);
}
namespace ufc3::nx {
static void CaptureImport(Breadcrumb& target, const char* name, const PPCContext& context) noexcept {
    size_t i = 0;
    for (; name[i] && i + 1 < sizeof(target.name); ++i) target.name[i] = name[i];
    target.name[i] = 0;
    target.lr = uint32_t(context.lr); target.stack = context.r1.u32;
    target.r3 = context.r3.u32; target.r4 = context.r4.u32;
    target.r13 = context.r13.u32;
}
void RecordGuestImportForFault(const char* name, const PPCContext& context) noexcept {
    Ufc3AudioObserveImport(name,uint32_t(context.lr),context.r3.u32,context.r4.u32);
    CaptureImport(breadcrumb, name, context);
}
void RecordBlockedGuestImport(const char* name, const PPCContext& context) noexcept {
    CaptureImport(blocked_import.call, name, context);
    blocked_import.r5 = context.r5.u32; blocked_import.r6 = context.r6.u32;
    blocked_import.r7 = context.r7.u32; blocked_import.r8 = context.r8.u32;
}
bool ArmNativeFaultReportForTitle() {
    if (!fault_file_ready || fault_writing.test_and_set(std::memory_order_acquire)) return false;
    bool ok = false;
    if (!terminal_recorded && !fault_pending) {
        title_phase.store(true, std::memory_order_relaxed);
        Text armed;
        FormatHeader(armed, "emergency report armed; no native event recorded since title launch");
        ok = armed.save();
    }
    fault_writing.clear(std::memory_order_release);
    return ok;
}
void RecordNativeTermination(const char* reason, uint64_t code, uintptr_t caller,
                             uintptr_t address, uintptr_t size) noexcept {
    if (!fault_file_ready || fault_writing.test_and_set(std::memory_order_acquire)) return;
    if (!terminal_recorded) {
        terminal_recorded = true;
        Text text;
        if (fault_pending) FormatFault(text, pending_fault, "EXCEPTION DISPATCH INTERRUPTED BY TERMINATION", pending_breadcrumb);
        else { FormatHeader(text, "NATIVE TERMINATION REQUEST"); FormatBreadcrumb(text, breadcrumb); }
        FormatBlockedImport(text, blocked_import);
        text.append("termination_reason="); text.append(reason); text.append("\n");
        text.hex("termination_code=", code);
        text.hex("termination_caller=", caller);
        const auto image_base = ModuleBase();
        text.hex("nro_base=", image_base);
        text.hex("termination_caller_minus_nro_base=", caller - image_base);
        text.hex("break_address=", address); text.hex("break_size=", size);
        text.append("Original termination operation is forwarded unchanged.\n");
        text.save();
    }
    fault_writing.clear(std::memory_order_release);
}
void RecordNativeAssertion(const char* file, int line, const char* function,
                           const char* expression, uintptr_t caller) noexcept {
    if (!fault_file_ready || fault_writing.test_and_set(std::memory_order_acquire)) return;
    if (!terminal_recorded) {
        terminal_recorded = true;
        Text text;
        if (fault_pending) FormatFault(text, pending_fault, "EXCEPTION DISPATCH INTERRUPTED BY ASSERTION", pending_breadcrumb);
        else { FormatHeader(text, "NATIVE ASSERTION FAILURE"); FormatBreadcrumb(text, breadcrumb); }
        FormatBlockedImport(text, blocked_import);
        FormatAssertionDetails(text, file, line, function, expression);
        text.append("termination_reason=assert\n");
        text.hex("termination_code=", uint32_t(line));
        text.hex("termination_caller=", caller);
        const auto image_base = ModuleBase();
        text.hex("nro_base=", image_base);
        text.hex("termination_caller_minus_nro_base=", caller - image_base);
        text.append("Original assertion operation is forwarded unchanged.\n");
        text.save();
    }
    fault_writing.clear(std::memory_order_release);
}
bool InitializeNativeFaultReport() {
    const auto module_base = ModuleBase();
    if (!module_base || (module_base & 4095)) return false;
    auto* fs = fsdevGetDeviceFileSystem("sdmc");
    if (!fs || fault_file_ready) return false;
    constexpr const char* path = "/switch/ufc3/crash-0.136.log";
    // Existing reports are reset only after opening succeeds and the writer is
    // exercised. The normal runtime.log retains its prior sessions.
    fsFsCreateFile(fs, path, sizeof(fault_text), 0);
    if (R_FAILED(fsFsOpenFile(fs, path, FsOpenMode_Read | FsOpenMode_Write, &fault_file))) return false;
    auto fail = [] { fsFileClose(&fault_file); return false; };
    if (R_FAILED(fsFileSetSize(&fault_file, sizeof(fault_text)))) return fail();
    ThreadExceptionFrameA64 frame{};
    frame.elr_el1 = module_base + 0x1234;
    frame.esr = 0x96000045; frame.far = 0x12345678;
    NxExceptionState sample{};
    sample.frame = &frame; sample.description = ThreadExceptionDesc_Other;
    Text test;
    FormatFault(test, sample, "SYNTHETIC FILE SELFTEST", breadcrumb);
    BlockedImport sample_import{};
    std::strcpy(sample_import.call.name, "__imp__FaultReportSelfTest");
    sample_import.call.lr = 0x823C7E68;
    sample_import.r8 = 0x87654321;
    FormatBlockedImport(test, sample_import);
    FormatAssertionDetails(test, "fault-selftest.cpp", 123, "SelfTest", "surface != nullptr");
    if (!test.save()) return fail();
    char actual[sizeof(fault_text) + 1]{};
    uint64_t read = 0;
    if (R_FAILED(fsFileRead(&fault_file, 0, actual, sizeof(fault_text), FsReadOption_None, &read)) ||
        read != sizeof(fault_text) || std::memcmp(actual, fault_text, sizeof(fault_text)) ||
        !std::strstr(actual, "pc_minus_nro_base=0x0000000000001234\n") ||
        !std::strstr(actual, "far=0x0000000012345678\n") ||
        !std::strstr(actual, "blocked_import=__imp__FaultReportSelfTest\n") ||
        !std::strstr(actual, "blocked_guest_lr=0x00000000823C7E68\n") ||
        !std::strstr(actual, "blocked_guest_r8=0x0000000087654321\n") ||
        !std::strstr(actual, "assert_file=fault-selftest.cpp\n") ||
        !std::strstr(actual, "assert_line=0x000000000000007B\n") ||
        !std::strstr(actual, "assert_function=SelfTest\n") ||
        !std::strstr(actual, "assert_expression=surface != nullptr\n")) return fail();
    Text armed;
    FormatHeader(armed, "emergency report armed; no native event recorded this run");
    if (!armed.save()) return fail();
    fault_writing.clear();
    fault_file_ready = true;
    REXLOG_INFO("Native report relocated module base (_start): {:016X}", module_base);
    return true;
}
}
namespace rex::arch {
void ExceptionHandler::Install(Handler function, void* data) {
    std::lock_guard<std::mutex> lock(registration_mutex);
    if (!function) std::abort();
    for (const auto& slot : slots)
        if (slot.function.load() == function && slot.data.load() == data) return;
    for (auto& slot : slots) {
        if (slot.function.load()) continue;
        slot.data.store(data, std::memory_order_relaxed);
        slot.order.store(next_order++, std::memory_order_relaxed);
        slot.function.store(function, std::memory_order_release);
        return;
    }
    std::abort();
}
void ExceptionHandler::Uninstall(Handler function, void* data) {
    std::lock_guard<std::mutex> lock(registration_mutex);
    for (auto& slot : slots)
        if (slot.function.load() == function && slot.data.load() == data)
            slot.function.store(nullptr, std::memory_order_release);
}
}
extern "C" bool ufc3_dispatch_exception(NxExceptionState* state) noexcept {
    using namespace rex::arch;
    auto& frame = *state->frame;
    auto& ctx = state->context;
    std::memcpy(ctx.x, frame.cpu_gprs, sizeof(frame.cpu_gprs));
    ctx.x[30] = frame.lr;
    ctx.sp = frame.sp;
    ctx.pc = frame.elr_el1;
    ctx.pstate = frame.pstate;
    BeginFault(*state);
    Exception exception;
    const auto ec = frame.esr >> 26;
    if (ec == 0x24 || ec == 0x25 || state->description == ThreadExceptionDesc_InstructionAbort) {
        const auto operation = (ec == 0x24 || ec == 0x25) && (frame.esr & (1u << 6))
            ? Exception::AccessViolationOperation::kWrite : Exception::AccessViolationOperation::kRead;
        exception.InitializeAccessViolation(&ctx, frame.far, operation);
    } else if (state->description == ThreadExceptionDesc_Trap) {
        exception.InitializeIllegalInstruction(&ctx);
    } else return FinishFault(false);
    struct Entry { Handler function; void* data; uint64_t order; };
    std::array<Entry, 16> snapshot{};
    size_t count = 0;
    for (auto& slot : slots) {
        if (const auto function = slot.function.load(std::memory_order_acquire))
            snapshot[count++] = {function, slot.data.load(), slot.order.load()};
    }
    for (size_t i = 1; i < count; ++i) {
        auto value = snapshot[i];
        size_t j = i;
        while (j && snapshot[j - 1].order > value.order) { snapshot[j] = snapshot[j - 1]; --j; }
        snapshot[j] = value;
    }
    try {
        for (size_t i = 0; i < count; ++i) {
            if (!snapshot[i].function(&exception, snapshot[i].data)) continue;
            std::memcpy(frame.cpu_gprs, ctx.x, sizeof(frame.cpu_gprs));
            frame.lr = ctx.x[30];
            frame.sp = ctx.sp;
            frame.elr_el1 = ctx.pc;
            frame.pstate = static_cast<u32>(ctx.pstate);
            return FinishFault(true);
        }
    } catch (...) {
        // Unwinding across a kernel exception entry is not supported.
    }
    return FinishFault(false);
}

extern "C" uint32_t ufc3_exception_probe_store(volatile uint32_t* address, uint32_t value);
namespace ufc3::nx {
namespace {
struct Probe { uint32_t* page; unsigned handled = 0; };
bool ProbeHandler(rex::arch::Exception* exception, void* data) {
    auto& probe = *static_cast<Probe*>(data);
    if (exception->code() != rex::arch::Exception::Code::kAccessViolation ||
        exception->access_violation_operation() != rex::arch::Exception::AccessViolationOperation::kWrite ||
        exception->fault_address() != reinterpret_cast<uintptr_t>(probe.page)) return false;
    if (R_FAILED(svcSetMemoryPermission(probe.page, 4096, Perm_Rw))) return false;
    ++probe.handled;
    return true; // Retry the original store with its registers preserved.
}
}
bool VerifyExceptionResume() {
    const uint32_t writes_before = observer_writes.load(std::memory_order_relaxed);
    auto* page = static_cast<uint32_t*>(memalign(4096, 4096));
    if (!page) return false;
    *page = 0;
    Probe probe{page};
    rex::arch::ExceptionHandler::Install(ProbeHandler, &probe);
    Result rc = svcSetMemoryPermission(page, 4096, Perm_R);
    uint32_t register_errors = 1;
    if (R_SUCCEEDED(rc)) register_errors = ufc3_exception_probe_store(page, 0xA55A1234);
    rex::arch::ExceptionHandler::Uninstall(ProbeHandler, &probe);
    const bool result = R_SUCCEEDED(rc) && !register_errors && probe.handled == 1 && *page == 0xA55A1234;
    if (R_FAILED(svcSetMemoryPermission(page, 4096, Perm_Rw))) svcExitProcess();
    if (!result)
        REXLOG_ERROR("Native fault probe details: permission={:08X} register_mask={:02X} handled={} value={:08X}",
                     rc, register_errors, probe.handled, *page);
    if (fault_file_ready)
        REXLOG_INFO("Native exception observer during resumed probe: writes={} last_io_status={:08X}",
                     observer_writes.load(std::memory_order_relaxed) - writes_before,
                     observer_write_error.load(std::memory_order_relaxed));
    std::free(page);
    return result;
}
} // namespace ufc3::nx
