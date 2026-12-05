// Integration target for the original SDK XThread and PPC kernel-call ABI.
// TestWorker verifies the title module and TLS; it does not call xstart.
#include <switch.h>
#include <rex/runtime.h>
#include <rex/logging.h>
#include <rex/cvar.h>
#include <rex/system/xthread.h>
#include <rex/system/function_dispatcher.h>
#include <rex/thread.h>
#include <rex/thread/mutex.h>
#include "xex_image_switch.h"
#include "kernel_imports_switch.h"
#include "file_import_checks.h"
#include "native_import_bindings.h"
#include <rex/kernel/xboxkrnl/rtl.h>
#include "xex_image_reference.h"
#include "title_module_reference.h"
#include "crypto/sha256.h"
#include <rex/system/user_module.h>
#include <rex/system/kernel_module.h>
#include <cstring>
#include <array>
#include <atomic>
#include <cstdio>
#include <stdexcept>
#include <sys/stat.h>

extern "C" {
void __imp__ExCreateThread(PPCContext&, uint8_t*);
void __imp__NtResumeThread(PPCContext&, uint8_t*);
void __imp__ExTerminateThread(PPCContext&, uint8_t*);
void __imp__KeTlsAlloc(PPCContext&, uint8_t*);
void __imp__KeTlsFree(PPCContext&, uint8_t*);
void __imp__KeTlsGetValue(PPCContext&, uint8_t*);
void __imp__KeTlsSetValue(PPCContext&, uint8_t*);
void __imp__sub_82B4E130(PPCContext&, uint8_t*);
void __imp__sub_82B4CB68(PPCContext&, uint8_t*);
}
using rex::X_STATUS;
using rex::xex2_opt_tls_info;
using rex::XEX_HEADER_TLS_INFO;
namespace rex::thread { void ShutdownSwitchTimerQueue(); }
namespace ufc3::nx { bool ShutdownNativeThreads(); }

namespace {
using namespace std::chrono_literals;
using namespace rex::system;
using namespace ufc3::nx;
struct TestState {
    std::unique_ptr<rex::thread::Event> allocated, written[2], read[2];
    std::atomic<uint32_t> slot{X_TLS_OUT_OF_INDEXES};
    std::atomic<unsigned> entered{0}, unwound{0};
    std::array<std::atomic<bool>, 2> results{};
    uint32_t image_base = 0, critical_section = 0;
    uint32_t protected_count = 0;
};
TestState* active_test = nullptr;
[[noreturn]] void Stop(const char* reason) {
    REXLOG_ERROR("Guest-thread stage failed: {}; exiting before live guest resources are released", reason);
    rex::FlushLogging();
    svcExitProcess();
    __builtin_unreachable();
}
void Await(rex::thread::Event* event) {
    if (rex::thread::Wait(event, false, 5s) != rex::thread::WaitResult::kSuccess)
        Stop("worker barrier timeout");
}
bool VerifyBoundServices(PPCContext& ctx, uint8_t* base, unsigned index) {
    auto* memory = rex::Runtime::instance()->memory();
    const uint32_t scratch = memory->SystemHeapAlloc(128);
    if (!scratch) Stop("bound-call scratch allocation");
    auto read32 = [&](uint32_t offset) { return uint32_t(*memory->TranslateVirtual<rex::be<uint32_t>*>(scratch + offset)); };
    auto write32 = [&](uint32_t offset, uint32_t value) { *memory->TranslateVirtual<rex::be<uint32_t>*>(scratch + offset) = value; };
    bool ok = true;
    ctx.r3.u32 = scratch; ctx.r4.u32 = 0; ctx.r5.u32 = index; ctx.r6.u32 = 0;
    InvokeTitleImport("NtCreateEvent", ctx, base);
    ok = ctx.r3.u32 == X_STATUS_SUCCESS && ok;
    const uint32_t handle = read32(0);
    if (!handle) Stop("bound NtCreateEvent");
    auto wait = [&] {
        ctx.r3.u32 = handle; ctx.r4.u32 = 0; ctx.r5.u32 = 0; ctx.r6.u32 = scratch + 16;
        InvokeTitleImport("NtWaitForSingleObjectEx", ctx, base);
        return ctx.r3.u32;
    };
    ok = wait() == X_STATUS_TIMEOUT && ok;
    ctx.r3.u32 = handle; ctx.r4.u32 = scratch + 4; InvokeTitleImport("NtSetEvent", ctx, base);
    ok = ctx.r3.u32 == X_STATUS_SUCCESS && read32(4) == 0 && ok;
    ctx.r3.u32 = handle; ctx.r4.u32 = scratch + 4; InvokeTitleImport("NtSetEvent", ctx, base);
    ok = ctx.r3.u32 == X_STATUS_SUCCESS && read32(4) == 1 && ok;
    ok = wait() == X_STATUS_SUCCESS && ok;
    ok = wait() == (index ? X_STATUS_TIMEOUT : X_STATUS_SUCCESS) && ok;
    ctx.r3.u32 = handle; InvokeTitleImport("NtClearEvent", ctx, base);
    ok = ctx.r3.u32 == X_STATUS_SUCCESS && wait() == X_STATUS_TIMEOUT && ok;
    ctx.r3.u32 = handle; InvokeTitleImport("NtClose", ctx, base);
    ok = ctx.r3.u32 == X_STATUS_SUCCESS && ok;
    ctx.r3.u32 = handle; ctx.r4.u32 = 0; InvokeTitleImport("NtSetEvent", ctx, base);
    ok = ctx.r3.u32 == X_STATUS_INVALID_HANDLE && ok;
    write32(32, 0); write32(36, 65536);
    ctx.r3.u32 = scratch + 32; ctx.r4.u32 = scratch + 36;
    ctx.r5.u32 = 0x3000; ctx.r6.u32 = 4; ctx.r7.u32 = 0;
    InvokeTitleImport("NtAllocateVirtualMemory", ctx, base);
    ok = ctx.r3.u32 == X_STATUS_SUCCESS && ok;
    const uint32_t address = read32(32), size = read32(36);
    if (!address || size < 65536) Stop("bound virtual allocation");
    auto* allocation = memory->TranslateVirtual<rex::be<uint32_t>*>(address);
    allocation[0] = 0x12345678 + index; allocation[(size - 4) / 4] = 0xAABBCCDD;
    ctx.r3.u32 = address; ctx.r4.u32 = scratch + 64; ctx.r5.u32 = 0;
    InvokeTitleImport("NtQueryVirtualMemory", ctx, base);
    ok = ctx.r3.u32 == X_STATUS_SUCCESS && read32(64 + 4) == address && read32(64 + 12) >= size &&
         read32(64 + 16) == 0x1000 && read32(64 + 20) == 4 &&
         uint32_t(allocation[0]) == 0x12345678 + index && uint32_t(allocation[(size - 4) / 4]) == 0xAABBCCDD && ok;
    write32(36, 0);
    ctx.r3.u32 = scratch + 32; ctx.r4.u32 = scratch + 36; ctx.r5.u32 = 0x8000; ctx.r6.u32 = 0;
    InvokeTitleImport("NtFreeVirtualMemory", ctx, base);
    ok = ctx.r3.u32 == X_STATUS_SUCCESS && ok;
    ctx.r3.u32 = address; ctx.r4.u32 = scratch + 64; ctx.r5.u32 = 0;
    InvokeTitleImport("NtQueryVirtualMemory", ctx, base);
    ok = ctx.r3.u32 == X_STATUS_SUCCESS && read32(64 + 16) == 0x10000 && ok;
    ctx.r3.u32 = scratch + 96; InvokeTitleImport("XamGetExecutionId", ctx, base);
    ok = ctx.r3.u32 == X_STATUS_SUCCESS && ok;
    const auto exec = read32(96);
    ok = exec && uint32_t(*memory->TranslateVirtual<rex::be<uint32_t>*>(exec + 12)) == 0x5451087D && ok;
    InvokeTitleImport("XGetLanguage", ctx, base);
    ok = ctx.r3.u32 == 1 && ok; // SDK's English-language behavior, not a host language query.
    memory->SystemHeapFree(scratch);
    return ok;
}
void TestWorker(PPCContext& ctx, uint8_t* base) {
    auto& state = *active_test;
    const unsigned index = ctx.r3.u32;
    if (index >= 2) Stop("worker index");
    struct UnwindProof { TestState& state; ~UnwindProof() { ++state.unwound; } } proof{state};
    ++state.entered;
    auto* thread = XThread::GetCurrentThread();
    auto* runtime = rex::Runtime::instance();
    auto* memory = runtime->memory();
    auto* pcr = memory->TranslateVirtual<X_KPCR*>(ctx.r13.u32);
    bool ok = rex::runtime::ThreadState::Get() == thread->thread_state() &&
              &ctx == thread->thread_state()->context() && ctx.r13.u32 == thread->pcr_ptr() &&
              uint32_t(pcr->pcr_ptr) == thread->pcr_ptr() &&
              uint32_t(pcr->prcb_data.current_thread) == thread->guest_object() &&
              uint32_t(pcr->tls_ptr) == thread->tls_ptr() &&
              uint32_t(thread->guest_object<X_KTHREAD>()->process) == runtime->kernel_state()->GetTitleProcess() &&
              ctx.r1.u32 <= uint32_t(pcr->stack_base_ptr) && ctx.r1.u32 > uint32_t(pcr->stack_end_ptr) &&
              uint32_t(pcr->stack_base_ptr) - uint32_t(pcr->stack_end_ptr) == kTitle_default_stack;
    // The original loader and SetExecutableModule configured the title process.
    auto* static_tls = memory->TranslateVirtual(thread->tls_ptr());
    const auto* tls_template = memory->TranslateVirtual(kTitle_tls_raw_address);
    ok = std::memcmp(static_tls, tls_template, kTitle_tls_raw_size) == 0 && ok;
    if (!index) {
        InvokeTitleImport("KeTlsAlloc", ctx, base);
        state.slot.store(ctx.r3.u32);
        state.allocated->Set();
    } else Await(state.allocated.get());
    const uint32_t slot = state.slot.load();
    ok = slot < kTitle_tls_slots && ok;
    if (slot < kTitle_tls_slots) {
        ctx.r3.u32 = slot;
        InvokeTitleImport("KeTlsGetValue", ctx, base);
        ok = ctx.r3.u32 == 0 && ok;
        ctx.r3.u32 = slot; ctx.r4.u32 = 0xABC00000 + index;
        InvokeTitleImport("KeTlsSetValue", ctx, base);
        ok = ctx.r3.u32 == 1 && ok;
    }
    state.written[index]->Set();
    Await(state.written[1 - index].get());
    if (slot < kTitle_tls_slots) {
        ctx.r3.u32 = slot;
        InvokeTitleImport("KeTlsGetValue", ctx, base);
        ok = ctx.r3.u32 == 0xABC00000 + index && ok;
    }
    uint32_t invalid = 0xBADC0DE;
    ok = !thread->GetTLSValue(kTitle_tls_slots, &invalid) && invalid == 0xBADC0DE && ok;
    ok = !thread->GetTLSValue(UINT32_MAX, &invalid) &&
         !thread->SetTLSValue(kTitle_tls_slots, 1) && !thread->SetTLSValue(UINT32_MAX, 1) && ok;
    // Execute two unchanged UFC3 implementations on this real SDK XThread.
    __imp__sub_82B4E130(ctx, base);
    ok = ctx.r3.u64 == 0 && ok;
    const auto* bytes = memory->TranslateVirtual(state.image_base);
    const uint32_t flags = uint32_t(bytes[280]) << 8 | bytes[281];
    const uint32_t expected = (flags & 0xA000) == 0xA000 ? 1 : 0;
    ctx.r3.u32 = state.image_base + (index ? 0x10000000 : 0);
    __imp__sub_82B4CB68(ctx, base);
    ok = ctx.r3.u32 == expected && ok;
    state.read[index]->Set();
    Await(state.read[1 - index].get());
    if (!index && slot < kTitle_tls_slots) {
        ctx.r3.u32 = slot;
        InvokeTitleImport("KeTlsFree", ctx, base);
        ok = ctx.r3.u32 == 1 && ok;
    }
    ok = VerifyBoundServices(ctx, base, index) && ok;
    ok = VerifyFileImports(ctx, base, index) && ok;
    for (unsigned iteration = 0; iteration < 100; ++iteration) {
        ctx.r3.u32 = state.critical_section; InvokeTitleImport("RtlEnterCriticalSection", ctx, base);
        ctx.r3.u32 = state.critical_section; InvokeTitleImport("RtlEnterCriticalSection", ctx, base);
        const auto previous = state.protected_count;
        rex::thread::MaybeYield();
        state.protected_count = previous + 1;
        ctx.r3.u32 = state.critical_section; InvokeTitleImport("RtlLeaveCriticalSection", ctx, base);
        ctx.r3.u32 = state.critical_section; InvokeTitleImport("RtlLeaveCriticalSection", ctx, base);
    }
    state.results[index].store(ok);
    ctx.r3.u32 = 0x600 + index;
    if (index) {
        InvokeTitleImport("ExTerminateThread", ctx, base);
        Stop("ExTerminateThread unexpectedly returned");
    }
    // Returning from this callback follows the SDK's implicit XThread::Exit.
}
bool VerifyModule(rex::Runtime& runtime, UserModule& module) {
    auto* memory = runtime.memory();
    const auto* xex = module.xex_module();
    if (module.title_id() != 0x5451087D || !module.is_executable() || module.is_dll_module() ||
        module.entry_point() != kTitle_entrypoint || module.stack_size() != kTitle_default_stack ||
        xex->base_address() != kExpectedImageBase || xex->image_size() != kExpectedImageSize ||
        xex->pe_sections().size() != kTitle_pe_sections ||
        xex->exception_directory_rva() != kTitle_exception_rva ||
        xex->exception_directory_size() != kTitle_exception_size) return false;
    if (!VerifyPatchedModuleImage(runtime, module)) return false;
    xex2_opt_tls_info* tls = nullptr;
    if (module.GetOptHeader(XEX_HEADER_TLS_INFO, &tls) != X_STATUS_SUCCESS || !tls ||
        uint32_t(tls->slot_count) != kTitle_tls_slots || uint32_t(tls->raw_data_address) != kTitle_tls_raw_address ||
        uint32_t(tls->data_size) != kTitle_tls_data_size || uint32_t(tls->raw_data_size) != kTitle_tls_raw_size) return false;
    auto* ldr = memory->TranslateVirtual<X_LDR_DATA_TABLE_ENTRY*>(module.hmodule_ptr());
    if (uint32_t(ldr->image_base) != kExpectedImageBase || uint32_t(ldr->entry_point) != kTitle_entrypoint ||
        uint32_t(ldr->xex_header_base) != module.guest_xex_header() || uint32_t(ldr->checksum) != module.handle()) return false;
    const auto* header = module.xex_header();
    if (std::memcmp(header, memory->TranslateVirtual(module.guest_xex_header()), uint32_t(header->header_size))) return false;
    const auto& libs = *xex->import_libraries();
    if (libs.size() != std::size(kTitleLibraries)) return false;
    unsigned imports = 0;
    for (size_t i = 0; i < libs.size(); ++i) {
        const auto& lib = libs[i]; const auto& expected = kTitleLibraries[i];
        // The SDK stores library basenames without .xex/.exe.
        std::string_view expected_name(expected.name);
        expected_name = expected_name.substr(0, expected_name.rfind('.'));
        if (lib.name != expected_name || lib.imports.size() != expected.count) return false;
        unsigned functions = 0, variables = 0;
        for (const auto& entry : lib.imports) {
            if (entry.thunk_address) ++functions; else ++variables;
            auto* exported = runtime.export_resolver()->GetExportByOrdinal(lib.name, entry.ordinal);
            if (!exported) return false;
            if (!entry.thunk_address && (!exported->is_implemented() || !exported->variable_ptr)) return false;
        }
        if (functions != expected.functions || variables != expected.variables) return false;
        imports += lib.imports.size();
        REXLOG_INFO("Original SDK import inventory: {} functions={} variables={} (function binding follows)", lib.name, functions, variables);
    }
    REXLOG_INFO("Original UserModule / XexModule / HMODULE / PE sections / image SHA256: PASS");
    REXLOG_INFO("Original title TLS metadata: slots={} template={:08X} raw={} data={} stack={:08X}",
                kTitle_tls_slots, kTitle_tls_raw_address, kTitle_tls_raw_size, kTitle_tls_data_size, kTitle_default_stack);
    REXLOG_INFO("Title import inventory verified: {}; 13 variable imports patched by the original loader", imports);
    return true;
}
bool VerifyThreads(rex::Runtime& runtime, const ufc3::nx::LoadedImage& image) {
    auto* kernel = runtime.kernel_state();
    auto* memory = runtime.memory();
    auto* dispatcher = runtime.function_dispatcher();
    if (!dispatcher->InitializeFunctionTable(0x82220000, 0x0103CDB0, image.base, image.size, true)) return false;
    const uint32_t start = dispatcher->AllocateThunk(&TestWorker, 0);
    if (!start) return false;
    if (!BindTitleImports(runtime, *kernel->GetExecutableModule()) || !PrepareFileImportChecks(runtime)) return false;
    TestState state;
    state.image_base = image.base;
    state.allocated = rex::thread::Event::CreateManualResetEvent(false);
    for (unsigned i = 0; i < 2; ++i) {
        state.written[i] = rex::thread::Event::CreateManualResetEvent(false);
        state.read[i] = rex::thread::Event::CreateManualResetEvent(false);
        if (!state.written[i] || !state.read[i]) return false;
    }
    if (!state.allocated) return false;
    const uint32_t outputs = memory->SystemHeapAlloc(128);
    if (!outputs) return false;
    active_test = &state;
    std::array<object_ref<XThread>, 2> workers;
    struct LiveThreadGuard {
        bool joined = true;
        ~LiveThreadGuard() { if (!joined) Stop("exception while guest threads remain live"); }
    } live;
    std::array<uint32_t, 2> ids{}, handles{};
    auto* process = memory->TranslateVirtual<X_KPROCESS*>(kernel->GetTitleProcess());
    const uint32_t initial_threads = process->thread_count; // includes Kernel Dispatch
    const uint32_t initial_bitmap = process->tls_slot_bitmap[0];
    PPCContext call{};
    auto* base = memory->virtual_membase();
    state.critical_section = outputs + 64;
    call.r3.u32 = state.critical_section;
    InvokeTitleImport("RtlInitializeCriticalSection", call, base);
    // Dynamic lookups use the same selected implementation policy.
    auto xbox = kernel->GetKernelModule("xboxkrnl.exe");
    const auto* selected = &kNativeImports[0];
    const uint32_t lookup = xbox->GetProcAddressByOrdinal(selected->ordinal, image.entry);
    if (!lookup || dispatcher->GetFunction(lookup) != selected->function ||
        kernel->GetKernelModule("xam.xex")->GetProcAddressByOrdinal(703, image.entry))
        Stop("dynamic export lookup policy");
    for (unsigned i = 0; i < 2; ++i) {
        live.joined = false;
        call.r3.u32 = outputs + i * 8; call.r4.u32 = 0; // inherit the real XEX default stack
        call.r5.u32 = outputs + i * 8 + 4; call.r6.u32 = 0;
        call.r7.u32 = start; call.r8.u32 = i;
        call.r9.u32 = 1; // title process + create suspended
        InvokeTitleImport("ExCreateThread", call, base);
        if (call.r3.u32 != X_STATUS_SUCCESS) Stop("ExCreateThread");
        handles[i] = *memory->TranslateVirtual<rex::be<uint32_t>*>(outputs + i * 8);
        ids[i] = *memory->TranslateVirtual<rex::be<uint32_t>*>(outputs + i * 8 + 4);
        auto lock = rex::thread::global_critical_region::AcquireDirect();
        workers[i] = kernel->object_table()->LookupObject<XThread>(handles[i]);
        if (!workers[i] || workers[i]->thread_id() != ids[i]) Stop("thread handle/id marshaling");
    }
    if (state.entered.load() || workers[0]->pcr_ptr() == workers[1]->pcr_ptr() ||
        workers[0]->tls_ptr() == workers[1]->tls_ptr() || ids[0] == ids[1]) Stop("suspended isolation");
    if (uint32_t(process->thread_count) != initial_threads + 2) Stop("process thread registration");
    REXLOG_INFO("PPC ExCreateThread ABI / suspended title threads / distinct PCR and TLS: PASS");
    for (unsigned i = 0; i < 2; ++i) {
        call.r3.u32 = handles[i]; call.r4.u32 = outputs + 16;
        InvokeTitleImport("NtResumeThread", call, base);
        if (call.r3.u32 != X_STATUS_SUCCESS ||
            uint32_t(*memory->TranslateVirtual<rex::be<uint32_t>*>(outputs + 16)) != 1)
            Stop("NtResumeThread ABI");
    }
    uint64_t timeout = static_cast<uint64_t>(-int64_t(60 * 10000000));
    for (auto& worker : workers)
        if (worker->Wait(0, 0, 0, &timeout) != X_STATUS_SUCCESS) Stop("XThread wait timeout");
    live.joined = true;
    bool ok = state.entered.load() == 2 && state.unwound.load() == 2 &&
              state.results[0].load() && state.results[1].load() && state.protected_count == 200 && uint32_t(process->thread_count) == initial_threads &&
              uint32_t(process->tls_slot_bitmap[0]) == initial_bitmap;
    for (unsigned i = 0; i < 2; ++i) {
        auto* kthread = workers[i]->guest_object<X_KTHREAD>();
        ok = kthread->terminated && uint32_t(kthread->exit_status) == 0x600 + i && ok;
        ok = workers[i]->Delete() == X_STATUS_SUCCESS && ok;
        workers[i].reset();
        ok = !kernel->GetThreadByID(ids[i]) && ok;
        auto lock = rex::thread::global_critical_region::AcquireDirect();
        ok = !kernel->object_table()->LookupObject<XThread>(handles[i]) && ok;
    }
    REXLOG_INFO("Bound kernel event / memory / recursive critical-section / XAM execution-ID calls: {}", ok ? "PASS" : "FAIL");
    memory->SystemHeapFree(outputs);
    active_test = nullptr;
    REXLOG_INFO("Bound title calls / XThread / PCR / TLS / UFC3 functions: {}", ok ? "PASS" : "FAIL");
    REXLOG_INFO("Implicit and ExTerminateThread exits / C++ unwind / process list and handle cleanup: {}", ok ? "PASS" : "FAIL");
    return ok;
}
}
int main(int argc, char** argv) {
    consoleInit(nullptr);
    mkdir("sdmc:/switch", 0777); mkdir("sdmc:/switch/ufc3", 0777);
    rex::LogConfig logging;
    logging.log_to_console = true; logging.log_file = "sdmc:/switch/ufc3/runtime.log";
    rex::InitLogging(logging); rex::cvar::Init(argc, argv);
    bool ready = false;
    REXLOG_INFO("UFC3 native runtime 0.10.0; file-import stage; game entrypoint is not executed");
    rex::FlushLogging();
    try {
        rex::Runtime runtime("sdmc:/switch/ufc3/game", "sdmc:/switch/ufc3/user");
        rex::RuntimeConfig config; config.tool_mode = true;
        config.kernel_init = [](rex::Runtime* runtime, KernelState*) { InitializeKernelModules(*runtime); };
        const auto status = runtime.Setup(std::move(config));
        if (status != X_STATUS_SUCCESS) throw std::runtime_error("Runtime::Setup failed");
        REXLOG_INFO("Original Runtime / KernelState initialization: PASS");
        {
            object_ref<UserModule> module(new UserModule(runtime.kernel_state()));
            const auto loaded = module->LoadFromFile("game:\\default.xex");
            if (loaded != X_STATUS_SUCCESS) throw std::runtime_error("Original UserModule::LoadFromFile failed");
            if (!VerifyModule(runtime, *module)) throw std::runtime_error("Title module metadata/image mismatch");
            if (!runtime.kernel_state()->RegisterUserModule(module)) throw std::runtime_error("Title module registration failed");
            runtime.kernel_state()->SetExecutableModule(module);
            if (!VerifyKernelModuleGlobals(runtime, *module)) throw std::runtime_error("Kernel variable initialization failed");
            auto* process = runtime.memory()->TranslateVirtual<X_KPROCESS*>(runtime.kernel_state()->GetTitleProcess());
            if (uint32_t(process->tls_static_data_address) != kTitle_tls_raw_address ||
                uint32_t(process->tls_data_size) != kTitle_tls_data_size ||
                uint32_t(process->kernel_stack_size) != kTitle_default_stack)
                throw std::runtime_error("Title process TLS/stack configuration mismatch");
            REXLOG_INFO("Original executable module / title process TLS and stack configuration: PASS");
            REXLOG_INFO("Starting title import dispatch and Xbox kernel services; xstart is not called");
            rex::FlushLogging();
            const ufc3::nx::LoadedImage image{module->xex_module()->base_address(), module->xex_module()->image_size(), module->entry_point()};
            ready = VerifyThreads(runtime, image);
        }
        runtime.Shutdown();
        ready = !rex::Runtime::instance() && !KernelState::shared() && ready;
        REXLOG_INFO("Original Runtime / KernelState / memory teardown: {}", ready ? "PASS" : "FAIL");
    } catch (const std::exception& error) {
        REXLOG_ERROR("File-import initialization exception: {}", error.what()); ready = false;
    }
    rex::thread::ShutdownSwitchTimerQueue();
    if (!ufc3::nx::ShutdownNativeThreads()) Stop("native teardown");
    REXLOG_INFO("File-import stage complete: {}", ready ? "PASS" : "FAIL"); rex::FlushLogging();
    std::printf("\nUFC3 file imports: %s\nAinda sem menu ou luta.\nRegistro: /switch/ufc3/runtime.log\n+: encerrar\n", ready ? "pronto" : "falha");
    padConfigureInput(1, HidNpadStyleSet_NpadStandard);
    PadState pad; padInitializeDefault(&pad);
    while (appletMainLoop()) { padUpdate(&pad); if (padGetButtonsDown(&pad) & HidNpadButton_Plus) break; consoleUpdate(nullptr); }
    rex::ShutdownLogging(); consoleExit(nullptr); return ready ? 0 : 1;
}
