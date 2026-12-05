// Integration target for the original SDK XThread and PPC kernel-call ABI.
// TestWorker verifies the title module and TLS; it does not call xstart.
#include <switch.h>
#include "video_preflight.inc"
#include "../game/ports/switch/graphics/fullscreen_scaler.inc"
#include "../game/ports/switch/graphics/video_config.inc"
#include "../game/ports/switch/graphics/overlay_state.inc"
extern "C" void Ufc3ReportAudioHealth();
#include <rex/runtime.h>
#include <rex/logging.h>
#include "../game/ports/switch/graphics/language_choice.inc"
#include <rex/cvar.h>
#include <rex/system/flags.h>
#include <rex/system/xthread.h>
#include <rex/system/function_dispatcher.h>
#include <rex/thread.h>
#include <rex/thread/mutex.h>
#include <rex/memory/utils.h>
#include <rex/chrono/clock.h>
#include "xex_image_switch.h"
#include "kernel_imports_switch.h"
#include "file_import_checks.h"
#include "ufc3_init.h"
#include "../game/generated/startup-callbacks/ufc3_audio_callback_table.h"
#include "../game/generated/startup-callbacks/ufc3_font_callback_table.h"
#include "../game/generated/startup-callbacks/ufc3_media_callback_table.h"
#include "../game/generated/startup-callbacks/ufc3_scene_callback_table.inc"
#include "../game/generated/startup-callbacks/ufc3_fight_callback_table.inc"
#include "../game/generated/startup-callbacks/ufc3_virtual_callback_table.inc"
#include "native_import_bindings.h"
#include "fault_report_switch.h"
#include "graphics/ufc3_gpu.h"
#include "graphics/me_init_packet.inc"
#include "calendar_cases.h"
#include <rex/input/input.h>
#include <rex/kernel/xboxkrnl/rtl.h>
#include "xex_image_reference.h"
#include "title_module_reference.h"
#include "crypto/sha256.h"
#include <rex/system/user_module.h>
#include <rex/system/kernel_module.h>
#include <rex/system/xam/app_manager.h>
#include <rex/system/xam/content_manager.h>
#include <rex/system/xam/user_profile.h>
#include <rex/system/xio.h>
#include <rex/system/info/file.h>
#include <rex/system/xevent.h>
#include <rex/system/xsemaphore.h>
#include <rex/system/xnotifylistener.h>
#include <rex/system/xexception.h>
#include <cstring>
#include <array>
#include <atomic>
#include <cstdio>
#include <stdexcept>
#include <vector>
#include <mutex>
#include <sys/stat.h>

REXCVAR_DECLARE(int32_t, audio_maxqframes);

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
void __imp__sub_8301E6E0(PPCContext&, uint8_t*);
void __imp__sub_831820A8(PPCContext&, uint8_t*);
void __imp__sub_823C8DC0(PPCContext&, uint8_t*);
void __imp__sub_824B2FD0(PPCContext&, uint8_t*);
void __imp__sub_823C37D0(PPCContext&, uint8_t*);
void __imp__sub_823C3870(PPCContext&, uint8_t*);
void __imp__sub_823C90F8(PPCContext&, uint8_t*);
void __imp__sub_823C75B0(PPCContext&, uint8_t*);
void __imp__sub_823C78D8(PPCContext&, uint8_t*);
void __imp__sub_823CC5B8(PPCContext&, uint8_t*);
void __imp__sub_823C36C8(PPCContext&, uint8_t*);
void __imp__sub_823CA9F8(PPCContext&, uint8_t*);
void __imp__sub_823CEFB8(PPCContext&, uint8_t*);
void __imp__sub_823CAC28(PPCContext&, uint8_t*);
void __imp__sub_823CE7A8(PPCContext&, uint8_t*);
void __imp__sub_823C3BE8(PPCContext&, uint8_t*);
void __imp__sub_823C3CD8(PPCContext&, uint8_t*);
void __imp__sub_827A7120(PPCContext&, uint8_t*);
void __imp__sub_83013D94(PPCContext&, uint8_t*);
}
using rex::X_STATUS;
using rex::X_RESULT;
using rex::X_HRESULT;
using rex::xex2_opt_tls_info;
using rex::XEX_HEADER_TLS_INFO;
namespace rex::thread { void ShutdownSwitchTimerQueue(); }
namespace ufc3::gpu { bool VerifyStandalonePresenter(); }
namespace ufc3::nx {
void BeginContentSelftest(unsigned);
void EndContentSelftest();
bool ShutdownNativeThreads();
void DrainGuestDpcs();
uint32_t RemoveGuestDpc(uint32_t);
bool VerifySwitchNetworkLoopback();
bool VerifySwitchNetworkState(uint32_t xnet, uint32_t wsa, const uint8_t* params);
bool VerifyLocalProfileServices(PPCContext&, uint8_t*);
void InitializeTitleInput();
std::unique_ptr<rex::system::IAudioSystem> CreateSwitchAudioSystem(rex::runtime::FunctionDispatcher* dispatcher);
}

namespace {
bool VerifyNativeVideoQueries(PPCContext&, uint8_t*);
bool VerifyNativeScaler(PPCContext&, uint8_t*);
using namespace std::chrono_literals;
using namespace rex::system;
using namespace ufc3::nx;
struct SuspendProbeState {
    std::unique_ptr<rex::thread::Event> entered;
    std::atomic<uint32_t> handle{0}, self_status{0xFFFFFFFF}, self_previous{0xFFFFFFFF};
    std::atomic<uint64_t> ticks{0};
    std::atomic<bool> stop{false}, self_returned{false};
    uint32_t self_output=0;
};
struct TestState {
    std::unique_ptr<rex::thread::Event> allocated, written[2], read[2], physical_ready[2];
    std::unique_ptr<rex::thread::Event> spin_held, spin_attempted, spin_done, spin_ready[2];
    std::atomic<bool> spin_interrupt_pass{false};
    uint32_t spin_lock = 0, spin_callback = 0, worker_pcr[2]{};
    std::mutex physical_checks_mutex;
    std::atomic<uint32_t> slot{X_TLS_OUT_OF_INDEXES};
    std::atomic<unsigned> entered{0}, unwound{0};
    std::array<std::atomic<bool>, 2> results{};
    std::unique_ptr<rex::thread::Event> try_held, try_failed, try_released, try_acquired, try_ready[2];
    uint32_t image_base = 0, critical_section = 0;
    uint32_t protected_count = 0;
    std::atomic<uint32_t> mutant_handle{0};
    std::unique_ptr<rex::thread::Event> mutant_held,mutant_attempted,mutant_partial,mutant_still_held,mutant_released,mutant_done;
    uint32_t delay_apc = 0, audio_callback = 0, media_probe = 0;
    uint32_t dpc_callback = 0, dpc_interrupt_callback = 0;
    uint32_t suspend_callback=0;
    std::array<SuspendProbeState,4> suspend_probes;
};
TestState* active_test = nullptr;
constexpr uint32_t kAudioProbeArgument = 0x55464333;
std::atomic<unsigned> audio_probe_callbacks{0};
void AudioRenderProbe(PPCContext& ctx, uint8_t* base) {
    const auto* argument = reinterpret_cast<const rex::be<uint32_t>*>(base + ctx.r3.u32);
    if (*argument == kAudioProbeArgument) ++audio_probe_callbacks;
}
[[noreturn]] void Stop(const char* reason) {
    ufc3::nx::RecordNativeTermination(reason, 0, reinterpret_cast<uintptr_t>(__builtin_return_address(0)));
    REXLOG_ERROR("Guest-thread stage failed: {}; exiting before live guest resources are released", reason);
    rex::FlushLogging();
    svcExitProcess();
    __builtin_unreachable();
}
#include "startup_watchdog.inc"

void Await(rex::thread::Event* event) {
    if (rex::thread::Wait(event, false, 5s) != rex::thread::WaitResult::kSuccess)
        Stop("worker barrier timeout");
}
// Worker 0 hashes the XEX and 71 assets; worker 1 only exercises file ABI.
// Keep short synchronization checks at five seconds, but let SD IO finish
// before either worker starts physical-page accounting. The main XThread
// join and independent setup watchdog remain bounded as before.
void AwaitFileChecks(rex::thread::Event* peer, unsigned worker) {
    REXLOG_INFO("Worker {} finished file checks; waiting up to 60s for peer before physical accounting", worker);
    if (rex::thread::Wait(peer, false, 60s) != rex::thread::WaitResult::kSuccess)
        Stop("file verification barrier timeout");
    REXLOG_INFO("File verification barrier: PASS (worker {})", worker);
}
#include "rtl_memory_checks.inc"
#include "text_conversion_checks.inc"
#include "simd_optimization_checks.inc"
#include "font_checks.inc"
#include "media_checks.inc"
#include "scene_checks.inc"
#include "fight_checks.inc"
#include "virtual_checks.inc"
#include "portuguese_checks.inc"
#include "mutant_checks.inc"
#include "suspend_checks.inc"
#include "timer_checks.inc"
#include "duplicate_checks.inc"
#include "voice_checks.inc"
#include "network_logon_checks.inc"
#include "content_storage_checks.inc"
#include "local_game_context_checks.inc"
#include "sha256_checks.inc"
#include "achievement_checks.inc"

bool VerifyClockImports(PPCContext& ctx, uint8_t* base, unsigned index) {
    auto* memory = rex::Runtime::instance()->memory();
    const uint32_t scratch = memory->SystemHeapAlloc(32);
    if (!scratch) Stop("clock import scratch allocation");
    memory->Fill(scratch, 32, 0xA5);
    auto sample = [&] {
        ctx.r3.u32 = scratch + 8;
        InvokeTitleImport("KeQuerySystemTime", ctx, base);
        return uint64_t(*memory->TranslateVirtual<rex::be<uint64_t>*>(scratch + 8));
    };
    const auto before = rex::chrono::Clock::QueryGuestSystemTime();
    const uint64_t first = sample();
    const auto after = rex::chrono::Clock::QueryGuestSystemTime();
    InvokeTitleImport("KeQueryPerformanceFrequency", ctx, base);
    const uint32_t frequency = ctx.r3.u32;
    const uint64_t ticks0 = rex::chrono::Clock::QueryGuestTickCount();
    rex::thread::Sleep(2ms);
    const uint64_t ticks1 = rex::chrono::Clock::QueryGuestTickCount();
    const uint64_t second = sample();
    bool ok = first >= before && first <= after && second >= first &&
              frequency && frequency == rex::chrono::Clock::guest_tick_frequency() && ticks1 > ticks0;
    // Only the eight output bytes may change; this catches PPC pointer,
    // endianness and write-width errors in the imported-call path.
    const auto* bytes = memory->TranslateVirtual(scratch);
    for (unsigned i = 0; i < 32; ++i)
        if ((i < 8 || i >= 16) && bytes[i] != 0xA5) ok = false;
    ctx.r3.u32 = 0; InvokeTitleImport("KeQuerySystemTime", ctx, base);
    memory->SystemHeapFree(scratch);
    REXLOG_INFO("Bound KeQuerySystemTime / big-endian 64-bit output and canaries / timebase frequency: {} (worker {}, frequency={})", ok ? "PASS" : "FAIL", index, frequency);
    return ok;
}
bool VerifyCalendarImports(PPCContext& ctx, uint8_t* base, unsigned index) {
    auto* memory = rex::Runtime::instance()->memory();
    const uint32_t scratch = memory->SystemHeapAlloc(96);
    if (!scratch) Stop("calendar import scratch allocation");
    auto* bytes = memory->TranslateVirtual(scratch);
    auto* input = memory->TranslateVirtual<rex::be<uint64_t>*>(scratch + 8);
    auto* fields = memory->TranslateVirtual<rex::be<uint16_t>*>(scratch + 32);
    auto* output = memory->TranslateVirtual<rex::be<uint64_t>*>(scratch + 64);
    auto guards_ok = [&] {
        for (unsigned i = 0; i < 96; ++i)
            if (!(i >= 8 && i < 16) && !(i >= 32 && i < 48) && !(i >= 64 && i < 72) && bytes[i] != 0xA5) return false;
        return true;
    };
    bool ok = true;
    for (const auto& item : kCalendarCases) {
        memory->Fill(scratch, 96, 0xA5); *input = item.ticks;
        ctx.r3.u32 = scratch + 8; ctx.r4.u32 = scratch + 32;
        InvokeTitleImport("RtlTimeToTimeFields", ctx, base);
        bool matches = uint64_t(*input) == item.ticks && guards_ok();
        for (unsigned i = 0; i < 8; ++i) matches = uint16_t(fields[i]) == item.fields[i] && matches;
        fields[7] = 0x1234; // The reverse conversion ignores the weekday input.
        ctx.r3.u32 = scratch + 32; ctx.r4.u32 = scratch + 64;
        InvokeTitleImport("RtlTimeFieldsToTime", ctx, base);
        matches = ctx.r3.u32 == 1 && uint64_t(*output) == item.ticks - item.ticks % 10000 &&
            uint64_t(*input) == item.ticks && uint16_t(fields[7]) == 0x1234 && guards_ok() && matches;
        for (unsigned i = 0; i < 7; ++i) matches = uint16_t(fields[i]) == item.fields[i] && matches;
        if (!matches) REXLOG_ERROR("NT calendar vector mismatch: ticks={:016X} worker={} reverse={:016X} status={:08X}", item.ticks, index, uint64_t(*output), ctx.r3.u32);
        ok = matches && ok;
    }
    for (const auto& item : kInvalidCalendarCases) {
        memory->Fill(scratch, 96, 0xA5);
        for (unsigned i = 0; i < 8; ++i) fields[i] = item[i];
        ctx.r3.u32 = scratch + 32; ctx.r4.u32 = scratch + 64;
        InvokeTitleImport("RtlTimeFieldsToTime", ctx, base);
        bool rejected = ctx.r3.u32 == 0 && uint64_t(*output) == 0xA5A5A5A5A5A5A5A5ULL && guards_ok();
        for (unsigned i = 0; i < 8; ++i) rejected = uint16_t(fields[i]) == item[i] && rejected;
        if (!rejected) REXLOG_ERROR("NT calendar invalid input mismatch: date={}-{}-{} time={}:{}:{}.{} status={:08X} output={:016X}",
            item[0], item[1], item[2], item[3], item[4], item[5], item[6], ctx.r3.u32, uint64_t(*output));
        ok = rejected && ok;
    }
    memory->SystemHeapFree(scratch);
    REXLOG_INFO("Bound NT calendar imports / UTC 100ns epochs / leap days / 64-bit limits / PPC endian and canaries: {} (worker {}, {} valid, {} invalid)",
                ok ? "PASS" : "FAIL", index, std::size(kCalendarCases), std::size(kInvalidCalendarCases));
    return ok;
}
bool VerifyMessageImport(PPCContext& ctx, uint8_t* base, unsigned index) {
    auto* kernel = rex::Runtime::instance()->kernel_state();
    auto* memory = rex::Runtime::instance()->memory();
    constexpr uint32_t missing = 0x80070490;
    static_assert(X_E_NOTFOUND == missing);
    // Exercise real AppManager dispatch in an isolated instance. This probe
    // must never install a synthetic app in the title's actual manager.
    class ProbeApp final : public rex::system::xam::App {
    public:
        explicit ProbeApp(KernelState* state) : App(state, 0xFFFE) {}
        rex::X_HRESULT DispatchMessageSync(uint32_t m, uint32_t b, uint32_t l) override {
            message = m; buffer = b; length = l; ++calls;
            return 0x81234567;
        }
        uint32_t message = 0, buffer = 0, length = 0, calls = 0;
    };
    bool ok = true;
    {
        rex::system::xam::AppManager isolated;
        auto probe = std::make_unique<ProbeApp>(kernel);
        auto* observed = probe.get();
        isolated.RegisterApp(std::move(probe));
        ok = uint32_t(isolated.DispatchMessageSync(0xFFFE, 0x7001B, 0x12345678, 0x87654321)) == 0x81234567 &&
             observed->calls == 1 && observed->message == 0x7001B &&
             observed->buffer == 0x12345678 && observed->length == 0x87654321;
        ok = uint32_t(isolated.DispatchMessageSync(0xFFFD, 0x7001B, 0xFEE10000, 0xFFFFFFFF)) == missing && observed->calls == 1 && ok;
    }
    ok = uint32_t(kernel->app_manager()->DispatchMessageSync(0xFFFE, 0x7001B, 0, 0)) == missing && ok;
    const uint32_t scratch = memory->SystemHeapAlloc(96);
    if (!scratch) Stop("message import scratch allocation");
    auto* words = memory->TranslateVirtual<rex::be<uint32_t>*>(scratch);
    memory->Fill(scratch, 96, 0xA5);
    words[0] = 2; words[1] = scratch + 32; words[2] = scratch + 36;
    std::array<uint8_t, 96> expected{};
    std::memcpy(expected.data(), memory->TranslateVirtual(scratch), expected.size());
    for (uint32_t app : {0xFAu, 0xFFFFFFFFu}) {
        for (uint32_t length : {0u, 12u}) {
            ctx.r3.u32 = app; ctx.r4.u32 = 0x7001B; ctx.r5.u32 = scratch; ctx.r6.u32 = length;
            InvokeTitleImport("XMsgInProcessCall", ctx, base);
            ok = ctx.r3.u32 == missing && !std::memcmp(expected.data(), memory->TranslateVirtual(scratch), expected.size()) && ok;
        }
    }
    // Unknown services must not dereference an arbitrary payload address.
    ctx.r3.u32 = 0xFFFFFFFF; ctx.r4.u32 = 0x7001B; ctx.r5.u32 = 0xFEE10000; ctx.r6.u32 = 0xFFFFFFFF;
    InvokeTitleImport("XMsgInProcessCall", ctx, base);
    ok = ctx.r3.u32 == missing && ok;
    const PPCContext saved = ctx;
    ctx.r3.u32 = 2; ctx.r4.u32 = scratch + 32; ctx.r5.u32 = scratch + 36; ctx.lr = 0x823C7E68;
    __imp__sub_824B2FD0(ctx, base);
    ok = ctx.r3.u32 == 1168 && ctx.r1.u32 == saved.r1.u32 && ctx.r13.u32 == saved.r13.u32 &&
         ctx.lr == 0x823C7E68 && !std::memcmp(expected.data(), memory->TranslateVirtual(scratch), expected.size()) && ok;
    ctx = saved;
    memory->SystemHeapFree(scratch);
    REXLOG_INFO("Bound XMsgInProcessCall / isolated dispatcher / missing-service HRESULT / untouched payload / original 824B2FD0 error conversion: {} (worker {})",
                 ok ? "PASS" : "FAIL", index);
    return ok;
}
void DelayApc(PPCContext& ctx, uint8_t*) {
    auto* memory = rex::Runtime::instance()->memory();
    auto* marker = memory->TranslateVirtual<rex::be<uint32_t>*>(ctx.r3.u32);
    *marker = ctx.r4.u32 ^ ctx.r5.u32;
}

bool VerifyMainThreadServices(PPCContext& ctx, uint8_t* base, unsigned index) {
    auto* memory = rex::Runtime::instance()->memory();
    auto* kthread = XThread::GetCurrentThread()->guest_object<X_KTHREAD>();
    const uint32_t saved_error = kthread->last_error;
    const PPCContext saved = ctx;
    const uint32_t scratch = memory->SystemHeapAlloc(128);
    if (!scratch) Stop("main thread services scratch allocation");
    auto* bytes = memory->TranslateVirtual(scratch);
    std::memset(bytes, 0xA5, 128);
    bool ok = true;
    const auto check = [&](bool pass, const char* stage) {
        if (!pass) REXLOG_ERROR("Main thread services test failed: {} worker={} r3={:08X}",
                                 stage, index, ctx.r3.u32);
        ok = pass && ok;
    };
    const auto word = [&](uint32_t offset) -> rex::be<uint32_t>& {
        return *memory->TranslateVirtual<rex::be<uint32_t>*>(scratch + offset);
    };
    ctx.r3.u32 = 0; ctx.r4.u32 = 1024;
    InvokeTitleImport("FscSetCacheElementCount", ctx, base);
    check(ctx.r3.u32 == X_STATUS_NOT_SUPPORTED, "SD cache resize status");
    kthread->last_error = 0xDEADBEEF;
    ctx.r3.u32 = 4 * 1024 * 1024; ctx.lr = 0x823C7E68;
    __imp__sub_823C78D8(ctx, base);
    check(ctx.r3.u32 == 0 && kthread->last_error == 50 &&
          ctx.r1.u64 == saved.r1.u64 && ctx.r13.u64 == saved.r13.u64 &&
          ctx.lr == 0x823C7E68, "original 4 MiB cache fallback and last error");
    kthread->last_error = saved_error;

    ctx.r3.u32 = scratch + 16;
    InvokeTitleImport("XGetVideoMode", ctx, base);
    check(ufc3::video_check::MatchesMode(&word(16),ufc3::gpu::video::Startup540()), "selected guest video fields");
    ctx.r3.u32 = 0;
    InvokeTitleImport("XGetVideoMode", ctx, base);
    InvokeTitleImport("XGetGameRegion", ctx, base);
    check(ctx.r3.u32 == 0xFFFF, "ReXGlue NTSC region mask");

    auto* interval = memory->TranslateVirtual<rex::be<uint64_t>*>(scratch + 72);
    const auto delay = [&](uint64_t ticks, uint32_t pointer, bool alertable = false) {
        *interval = ticks;
        ctx.r3.u32 = 1; ctx.r4.u32 = alertable; ctx.r5.u32 = pointer;
        InvokeTitleImport("KeDelayExecutionThread", ctx, base);
        return ctx.r3.u32;
    };
    auto before = armGetSystemTick();
    check(delay(static_cast<uint64_t>(-30000LL), scratch + 72) == X_STATUS_SUCCESS &&
          armTicksToNs(armGetSystemTick() - before) >= 2000000, "relative 3 ms sleep");
    const uint64_t now = rex::chrono::Clock::QueryGuestSystemTime();
    check(delay(now - 10000, scratch + 72) == X_STATUS_SUCCESS, "expired absolute time");
    check(delay(now + 40000, scratch + 72) == X_STATUS_SUCCESS &&
          rex::chrono::Clock::QueryGuestSystemTime() >= now + 40000, "future absolute time");
    check(delay(0, scratch + 72) == X_STATUS_SUCCESS &&
          delay(0, 0) == X_STATUS_INVALID_PARAMETER, "yield and null interval");
    XThread::GetCurrentThread()->EnqueueApc(active_test->delay_apc, scratch + 96, 0xAA55AA55, 0x55555555);
    check(delay(0, scratch + 72) == X_STATUS_SUCCESS && word(96) == 0xA5A5A5A5,
          "nonalertable delay preserves APC");
    check(delay(static_cast<uint64_t>(-20000LL), scratch + 72, true) == X_STATUS_USER_APC &&
          word(96) == 0xFF00FF00, "alertable delay dispatches guest APC");
    check(delay(0, scratch + 72, true) == X_STATUS_SUCCESS, "APC delivered once");
    *interval = 0;

    ctx.r3.u32 = scratch + 88; ctx.r4.u32 = 0; ctx.r5.u32 = 3; ctx.r6.u32 = 2;
    InvokeTitleImport("NtCreateSemaphore", ctx, base);
    check(ctx.r3.u32 == X_STATUS_INVALID_PARAMETER && word(88) == 0xA5A5A5A5, "invalid semaphore count");
    ctx.r3.u32 = scratch + 88; ctx.r4.u32 = 0; ctx.r5.u32 = 0; ctx.r6.u32 = 2;
    InvokeTitleImport("NtCreateSemaphore", ctx, base);
    const uint32_t semaphore = word(88);
    if (ctx.r3.u32 != X_STATUS_SUCCESS || !semaphore) Stop("semaphore creation");
    const auto wait = [&] {
        ctx.r3.u32 = semaphore; ctx.r4.u32 = 1; ctx.r5.u32 = 0; ctx.r6.u32 = scratch + 72;
        InvokeTitleImport("NtWaitForSingleObjectEx", ctx, base);
        return ctx.r3.u32;
    };
    const auto release = [&](uint32_t count) {
        ctx.r3.u32 = semaphore; ctx.r4.u32 = count; ctx.r5.u32 = scratch + 92;
        InvokeTitleImport("NtReleaseSemaphore", ctx, base);
        return ctx.r3.u32;
    };
    check(wait() == X_STATUS_TIMEOUT, "empty semaphore");
    check(release(2) == X_STATUS_SUCCESS && word(92) == 0, "release two permits");
    check(release(1) == X_STATUS_SEMAPHORE_LIMIT_EXCEEDED, "semaphore limit");
    check(wait() == X_STATUS_SUCCESS && wait() == X_STATUS_SUCCESS &&
          wait() == X_STATUS_TIMEOUT, "consume exactly two permits");
    ctx.r3.u32 = semaphore;
    InvokeTitleImport("NtClose", ctx, base);
    check(ctx.r3.u32 == X_STATUS_SUCCESS, "close semaphore handle");
    for (unsigned i = 0; i < 128; ++i)
        if (!(i >= 16 && i < 64) && !(i >= 72 && i < 80) && !(i >= 88 && i < 100))
            check(bytes[i] == 0xA5, "scratch canary");
    check(ctx.r1.u64 == saved.r1.u64 && ctx.r13.u64 == saved.r13.u64, "PPC stack and PCR");
    ctx = saved;
    memory->SystemHeapFree(scratch);
    REXLOG_INFO("Bound original filesystem cache fallback / selected video mode / NTSC region / timed delay / semaphore permits: {} (worker {})",
                ok ? "PASS" : "FAIL", index);
    return ok;
}
bool VerifyTitleNotificationsAndInlineEvents(PPCContext& ctx, uint8_t* base, unsigned index) {
    auto* memory = rex::Runtime::instance()->memory();
    const PPCContext saved = ctx;
    const uint32_t scratch = memory->SystemHeapAlloc(64);
    if (!scratch) Stop("title notification scratch allocation");
    memory->Fill(scratch, 64, 0xA5);
    using Record = X_EX_TITLE_TERMINATE_REGISTRATION;
    constexpr uint32_t original_record = 0x8334ED90;
    auto* registration = memory->TranslateVirtual<Record*>(scratch);
    const auto* original = memory->TranslateVirtual<const Record*>(original_record);
    std::memcpy(registration, original, sizeof(Record));
    bool ok = uint32_t(registration->notification_routine) == 0x83022950 &&
              uint32_t(registration->priority) == 0x7D800000;
    // Use the title's exact packed descriptor in private scratch storage.
    // The game adds its own copy later. Keep these tests isolated from it.
    if (index == 0) {
        ctx.r3.u32 = scratch; ctx.r4.u32 = 1;
        InvokeTitleImport("ExRegisterTitleTerminateNotification", ctx, base);
        ctx.r3.u32 = scratch; ctx.r4.u32 = 0;
        InvokeTitleImport("ExRegisterTitleTerminateNotification", ctx, base);
        ctx.r3.u32 = 0; ctx.r4.u32 = 1;
        InvokeTitleImport("ExRegisterTitleTerminateNotification", ctx, base);
    }
    ok = (std::memcmp(registration, original, sizeof(Record)) == 0) && ok;
    auto* event = memory->TranslateVirtual<X_KEVENT*>(scratch + 32);
    *event = {};
    event->header.type = 1; // Caller-owned auto-reset event.
    *memory->TranslateVirtual<rex::be<uint64_t>*>(scratch + 48) = 0;
    auto signal = [&](const char* name) {
        ctx.r3.u32 = scratch + 32; ctx.r4.u32 = 0; ctx.r5.u32 = 0;
        InvokeTitleImport(name, ctx, base);
        return ctx.r3.u32;
    };
    auto wait = [&] {
        ctx.r3.u32 = scratch + 32; ctx.r4.u32 = 0; ctx.r5.u32 = 1;
        ctx.r6.u32 = 0; ctx.r7.u32 = scratch + 48;
        InvokeTitleImport("KeWaitForSingleObject", ctx, base);
        return ctx.r3.u32;
    };
    ok = (signal("KeSetEvent") == 0) && ok;
    const uint32_t handle = event->header.wait_list_blink;
    if (!handle || uint32_t(event->header.wait_list_flink) != kXObjSignature)
        Stop("inline event registration");
    ok = (signal("KeSetEvent") == 1) && ok;
    ok = (signal("KeResetEvent") == 1 && wait() == X_STATUS_TIMEOUT) && ok;
    ok = (signal("KeSetEvent") == 0 && wait() == X_STATUS_SUCCESS && wait() == X_STATUS_TIMEOUT) && ok;
    ctx.r3.u32 = handle;
    InvokeTitleImport("NtClose", ctx, base);
    ok = (ctx.r3.u32 == X_STATUS_SUCCESS && ctx.r1.u64 == saved.r1.u64) && ok;
    const auto* bytes = memory->TranslateVirtual(scratch);
    for (unsigned i = 16; i < 32; ++i) ok = (bytes[i] == 0xA5) && ok;
    for (unsigned i = 56; i < 64; ++i) ok = (bytes[i] == 0xA5) && ok;
    ctx = saved;
    memory->SystemHeapFree(scratch);
    REXLOG_INFO("Bound title termination registration and inline event set/reset/wait: {} (worker {})",
                ok ? "PASS" : "FAIL", index);
    return ok;
}
bool VerifyAudioStartupImports(PPCContext& ctx, uint8_t* base, unsigned index) {
    auto* memory = rex::Runtime::instance()->memory();
    const PPCContext saved = ctx;
    const uint32_t scratch = memory->SystemHeapAlloc(192);
    if (!scratch) Stop("audio imports scratch allocation");
    memory->Fill(scratch, 192, 0xA5);
    auto* pointers = memory->TranslateVirtual<rex::be<uint32_t>*>(scratch + 12);
    auto* events = memory->TranslateVirtual<X_KEVENT*>(scratch + 32);
    for (uint32_t i = 0; i < 3; ++i) {
        pointers[i] = scratch + 32 + i * sizeof(X_KEVENT);
        events[i] = {};
        events[i].header.type = 1;
    }
    *memory->TranslateVirtual<rex::be<uint64_t>*>(scratch + 80) = 0;
    auto wait = [&](uint32_t type, uint32_t timeout, uint32_t count = 3) {
        ctx.r3.u32 = count; ctx.r4.u32 = scratch + 12; ctx.r5.u32 = type;
        ctx.r6.u32 = 3; ctx.r7.u32 = 1; ctx.r8.u32 = 0;
        ctx.r9.u32 = timeout; ctx.r10.u32 = scratch + 104;
        InvokeTitleImport("KeWaitForMultipleObjects", ctx, base);
        return ctx.r3.u32;
    };
    auto signal = [&](unsigned i) {
        ctx.r3.u32 = pointers[i]; ctx.r4.u32 = 0; ctx.r5.u32 = 0;
        InvokeTitleImport("KeSetEvent", ctx, base);
        return ctx.r3.u32 == 0;
    };
    // Resolve all three caller-owned objects on the first wait, before any set.
    bool ok = wait(1, scratch + 80) == X_STATUS_TIMEOUT;
    ok = (wait(1, scratch + 80, 65) == X_STATUS_INVALID_PARAMETER &&
          wait(1, 1) == X_STATUS_INVALID_PARAMETER) && ok;
    const uint32_t third = pointers[2];
    pointers[2] = 1;
    ok = (wait(1, scratch + 80) == X_STATUS_INVALID_HANDLE) && ok;
    pointers[2] = third;
    ok = signal(1) && ok;
    ok = (wait(0, scratch + 80) == X_STATUS_TIMEOUT && wait(1, scratch + 80) == 1 &&
          wait(1, scratch + 80) == X_STATUS_TIMEOUT) && ok;
    for (unsigned i = 0; i < 3; ++i) ok = signal(i) && ok;
    ok = (wait(0, scratch + 80) == X_STATUS_SUCCESS && wait(1, scratch + 80) == X_STATUS_TIMEOUT) && ok;
    // Exercise the title's original three-event helper and its timeout ABI.
    ctx.r3.u32 = scratch; ctx.r4.u32 = 0; ctx.lr = 0x8301FF08;
    __imp__sub_8301E6E0(ctx, base);
    ok = (ctx.r3.u32 == 1 && ctx.lr == 0x8301FF08) && ok;
    ok = signal(0) && ok;
    ctx.r3.u32 = scratch; ctx.r4.u32 = 0; ctx.lr = 0x8301FF08;
    __imp__sub_8301E6E0(ctx, base);
    ok = (ctx.r3.u32 == 0 && ctx.lr == 0x8301FF08) && ok;
    for (unsigned i = 0; i < 3; ++i) {
        const auto& event = events[i];
        if (event.header.wait_list_flink != kXObjSignature || !event.header.wait_list_blink) {
            ok = false;
            continue;
        }
        ctx.r3.u32 = event.header.wait_list_blink;
        InvokeTitleImport("NtClose", ctx, base);
        ok = (ctx.r3.u32 == X_STATUS_SUCCESS) && ok;
    }

    ctx.r3.u32 = 3; ctx.r4.u32 = 0xB; ctx.r5.u32 = scratch + 92; ctx.r6.u32 = 4; ctx.r7.u32 = scratch + 96;
    InvokeTitleImport("ExGetXConfigSetting", ctx, base);
    ok = (ctx.r3.u32 == X_STATUS_SUCCESS &&
          *memory->TranslateVirtual<rex::be<uint16_t>*>(scratch + 96) == 4) && ok;
    ctx.r3.u32 = scratch + 88;
    InvokeTitleImport("XAudioGetSpeakerConfig", ctx, base);
    const auto expected = *memory->TranslateVirtual<rex::be<uint32_t>*>(scratch + 92);
    ok = (ctx.r3.u32 == X_ERROR_SUCCESS && expected == 0x00010001 &&
          *memory->TranslateVirtual<rex::be<uint32_t>*>(scratch + 88) == expected) && ok;
    for (uint32_t invalid : {0u, scratch + 89, 0xFFFFFFFCu}) {
        ctx.r3.u32 = invalid;
        InvokeTitleImport("XAudioGetSpeakerConfig", ctx, base);
        ok = (ctx.r3.u32 == X_ERROR_BAD_ARGUMENTS) && ok;
    }
    ctx.r3.u32 = 1; ctx.r4.u32 = scratch + 104;
    InvokeTitleImport("XAudioGetVoiceCategoryVolume", ctx, base);
    bool volume = ctx.r3.u32 == X_ERROR_SUCCESS &&
                  *memory->TranslateVirtual<rex::be<float>*>(scratch + 104) == 1.0f &&
                  *memory->TranslateVirtual<rex::be<uint32_t>*>(scratch + 104) == 0x3F800000;
    for (uint32_t invalid : {0u, scratch + 105, 0xFFFFFFFCu}) {
        ctx.r3.u32 = 1; ctx.r4.u32 = invalid;
        InvokeTitleImport("XAudioGetVoiceCategoryVolume", ctx, base);
        volume = (ctx.r3.u32 == X_E_INVALIDARG) && volume;
    }
    const auto* bytes = memory->TranslateVirtual(scratch);
    for (unsigned i = 98; i < 192; ++i)
        if (i < 104 || i >= 108) ok = (bytes[i] == 0xA5) && ok;
    volume = volume && bytes[103] == 0xA5 && bytes[108] == 0xA5;
    ok = (ctx.r1.u64 == saved.r1.u64 && ctx.r13.u64 == saved.r13.u64) && ok;
    ctx = saved;
    memory->SystemHeapFree(scratch);
    REXLOG_INFO("Bound XAudio speaker config and original three-event kernel wait: {} (worker {})",
                ok ? "PASS" : "FAIL", index);
    REXLOG_INFO("Bound XAudio category volume / big-endian float / output canaries: {} (worker {})",
                volume ? "PASS" : "FAIL", index);
    return ok && volume;
}
bool VerifyNativeAudio(PPCContext& ctx, uint8_t* base) {
    auto* memory = rex::Runtime::instance()->memory();
    const PPCContext saved = ctx;
    const uint32_t scratch = memory->SystemHeapAlloc(0x2000);
    if (!scratch) Stop("native audio scratch allocation");
    auto* values = memory->TranslateVirtual<rex::be<uint32_t>*>(scratch);
    values[0] = active_test->audio_callback;
    values[1] = kAudioProbeArgument;
    ctx.r3.u32 = scratch; ctx.r4.u32 = scratch + 8;
    audio_probe_callbacks.store(0);
    InvokeTitleImport("XAudioRegisterRenderDriverClient", ctx, base);
    const uint32_t handle = values[2];
    bool pcm = ctx.r3.u32 == X_ERROR_SUCCESS && (handle & 0xFFFF0000) == 0x41550000;
    auto await_callbacks = [&](unsigned target) {
        const auto deadline = std::chrono::steady_clock::now() + 1500ms;
        while (audio_probe_callbacks.load() < target && std::chrono::steady_clock::now() < deadline)
            rex::thread::Sleep(2ms);
        return audio_probe_callbacks.load() >= target;
    };
    if (pcm) {
        pcm = await_callbacks(1);
        ctx.r3.u32 = handle; ctx.r4.u32 = scratch + 0x800;
        InvokeTitleImport("XAudioSubmitRenderDriverFrame", ctx, base);
        // Initial requests are issued without submissions. A request
        // beyond that budget confirms the audio device consumed our frame.
        const auto initial_requests = std::clamp(static_cast<unsigned>(REXCVAR_GET(audio_maxqframes)), 4u, 64u);
        pcm = (ctx.r3.u32 == X_ERROR_SUCCESS && await_callbacks(initial_requests + 1)) && pcm;
        ctx.r3.u32 = handle;
        InvokeTitleImport("XAudioUnregisterRenderDriverClient", ctx, base);
        pcm = (ctx.r3.u32 == X_ERROR_SUCCESS) && pcm;
        ctx.r3.u32 = handle;
        InvokeTitleImport("XAudioUnregisterRenderDriverClient", ctx, base);
        pcm = (ctx.r3.u32 == X_E_INVALIDARG) && pcm;
    }

    ctx.r3.u32 = scratch + 12;
    InvokeTitleImport("XMACreateContext", ctx, base);
    const uint32_t context = values[3];
    bool xma = ctx.r3.u32 == X_STATUS_SUCCESS && context && !(context & 0x3F);
    if (xma) {
        ctx.r3.u32 = context;
        InvokeTitleImport("MmGetPhysicalAddress", ctx, base);
        const uint32_t physical = ctx.r3.u32;
        ctx.r3.u32 = 2; ctx.r4.u32 = physical; ctx.r5.u32 = 0x40; ctx.r6.u32 = 0x404;
        InvokeTitleImport("MmMapIoSpace", ctx, base);
        xma = physical && ctx.r3.u32 == context;
        ctx.r3.u32 = context;
        InvokeTitleImport("XMAReleaseContext", ctx, base);
        xma = (ctx.r3.u32 == X_STATUS_SUCCESS) && xma;
        ctx.r3.u32 = 2; ctx.r4.u32 = physical; ctx.r5.u32 = 0x40; ctx.r6.u32 = 0x404;
        InvokeTitleImport("MmMapIoSpace", ctx, base);
        xma = (ctx.r3.u32 == 0) && xma;
    }
    ctx = saved;
    memory->SystemHeapFree(scratch);
    REXLOG_INFO("Native audio render client / callback / consumed PCM frame: {} ({} callbacks)",
                pcm ? "PASS" : "FAIL", audio_probe_callbacks.load());
    REXLOG_INFO("Native XMA context / physical alias / release: {}", xma ? "PASS" : "FAIL");
    return pcm && xma;
}
bool VerifyNetworkStartup(PPCContext& ctx, uint8_t* base) {
    const PPCContext saved = ctx;
    const uint32_t saved_error = XThread::GetLastError();
    auto* memory = rex::Runtime::instance()->memory();
    const uint32_t scratch = memory->SystemHeapAlloc(0x220);
    if (!scratch) Stop("network bootstrap scratch allocation");
    memory->Fill(scratch, 0x220, 0xA5);
    const std::array<uint8_t, 13> params{13, 1, 16, 16, 32, 32, 8, 8, 8, 2, 3, 4, 2};
    std::memcpy(memory->TranslateVirtual(scratch + 8), params.data(), params.size());
    auto* output = memory->TranslateVirtual<rex::be<uint16_t>*>(scratch + 32);
    auto* vendor = memory->TranslateVirtual<rex::be<uint32_t>*>(scratch + 32 + 0x18C);
    *vendor = 0x12345678;
    auto cleanup = [&](const char* name) {
        ctx.r3.u32 = 1;
        InvokeTitleImport(name, ctx, base);
        return ctx.r3.u32;
    };
    bool ok = VerifySwitchNetworkState(0, 0, nullptr);
    ctx.r3.u32 = 0; ctx.r4.u32 = scratch + 8;
    InvokeTitleImport("NetDll_XNetStartup", ctx, base);
    ok = ctx.r3.u32 == 10022 && ok;
    *memory->TranslateVirtual(scratch + 8) = 12;
    ctx.r3.u32 = 1; ctx.r4.u32 = scratch + 8;
    InvokeTitleImport("NetDll_XNetStartup", ctx, base);
    ok = ctx.r3.u32 == 10022 && VerifySwitchNetworkState(0, 0, nullptr) && ok;
    *memory->TranslateVirtual(scratch + 8) = 13;
    ctx.r3.u32 = 1; ctx.r4.u32 = scratch + 8; ctx.lr = 0x82F5FC28;
    __imp__sub_823CA9F8(ctx, base);
    if (ctx.r3.u32 != 0) Stop("original XNet startup could not initialize Horizon BSD service");
    ok = VerifySwitchNetworkState(1, 0, params.data()) && ctx.r1.u64 == saved.r1.u64 &&
         ctx.r13.u64 == saved.r13.u64 && ctx.lr == 0x82F5FC28 && ok;
    const bool loopback = VerifySwitchNetworkLoopback();
    ok = loopback && ok;
    // Native BSD bootstrap does not create an emulated Xbox network adapter.
    // Exercise the original title wrapper while XNet is initialized.
    const uint32_t link_error=XThread::GetLastError();
    ctx.lr=0x828AFB80;__imp__sub_823CAC28(ctx,base);
    ok = ctx.r3.u64==0&&ctx.lr==0x828AFB80&&ctx.r1.u64==saved.r1.u64&&
         ctx.r13.u64==saved.r13.u64&&!std::memcmp(&ctx.r14,&saved.r14,18*sizeof(ctx.r14))&&
         XThread::GetLastError()==link_error&&VerifySwitchNetworkState(1,0,params.data())&&ok;
    ctx.r3.u32 = 1; ctx.r4.u32 = 0x0202; ctx.r5.u32 = 0;
    InvokeTitleImport("NetDll_WSAStartup", ctx, base);
    ok = ctx.r3.u32 == 10014 && ok;
    ctx.r3.u32 = 1; ctx.r4.u32 = 0x0101; ctx.r5.u32 = scratch + 32;
    InvokeTitleImport("NetDll_WSAStartup", ctx, base);
    ok = ctx.r3.u32 == 10092 && uint16_t(output[0]) == 0xA5A5 &&
         uint32_t(*vendor) == 0x12345678 && VerifySwitchNetworkState(1, 0, params.data()) && ok;
    ctx.r3.u32 = 1; ctx.r4.u32 = 0x0202; ctx.r5.u32 = scratch + 32; ctx.lr = 0x82F5FC28;
    __imp__sub_823CEFB8(ctx, base);
    ok = ctx.r3.u32 == 0 && uint16_t(output[0]) == 0x0202 && uint16_t(output[1]) == 0x0202 &&
         uint32_t(*vendor) == 0x12345678 && ctx.r1.u64 == saved.r1.u64 &&
         ctx.r13.u64 == saved.r13.u64 && ctx.lr == 0x82F5FC28 &&
         VerifySwitchNetworkState(1, 1, params.data()) && ok;
    ctx.r3.u32 = 1; ctx.r4.u32 = 0x0102; ctx.r5.u32 = scratch + 32;
    InvokeTitleImport("NetDll_WSAStartup", ctx, base);
    ok = ctx.r3.u32 == 0 && uint16_t(output[0]) == 0x0102 && uint16_t(output[1]) == 0x0202 &&
         VerifySwitchNetworkState(1, 2, params.data()) && ok;
    ok = cleanup("NetDll_XNetCleanup") == 0 && VerifySwitchNetworkState(0, 2, params.data()) && ok;
    ok = cleanup("NetDll_WSACleanup") == 0 && VerifySwitchNetworkState(0, 1, params.data()) && ok;
    ok = cleanup("NetDll_WSACleanup") == 0 && VerifySwitchNetworkState(0, 0, nullptr) && ok;
    ok = cleanup("NetDll_WSACleanup") == UINT32_MAX && ok;
    ctx.r3.u32 = 1;
    InvokeTitleImport("NetDll_WSAGetLastError", ctx, base);
    ok = ctx.r3.u32 == 10093 && ok;
    ok = cleanup("NetDll_XNetCleanup") == 10093 && ok;
    ctx.r3.u32=1;InvokeTitleImport("NetDll_XNetGetEthernetLinkStatus",ctx,base);
    ok=ctx.r3.u64==0&&XThread::GetLastError()==10093&&VerifySwitchNetworkState(0,0,nullptr)&&ok;
    ctx.r3.u32 = 1; ctx.r4.u32 = 0;
    InvokeTitleImport("NetDll_XNetStartup", ctx, base);
    std::array<uint8_t, 13> defaults{}; defaults[0] = 13;
    ok = ctx.r3.u32 == 0 && VerifySwitchNetworkState(1, 0, defaults.data()) && ok;
    ok = cleanup("NetDll_XNetCleanup") == 0 && VerifySwitchNetworkState(0, 0, nullptr) && ok;
    const auto* bytes = memory->TranslateVirtual(scratch);
    ok = std::memcmp(bytes + 8, params.data(), params.size()) == 0 && ok;
    for (unsigned i = 0; i < 8; ++i) ok = bytes[i] == 0xA5 && ok;
    for (unsigned i = 21; i < 32; ++i) ok = bytes[i] == 0xA5 && ok;
    for (unsigned i = 32 + 0x190; i < 0x220; ++i) ok = bytes[i] == 0xA5 && ok;
    XThread::SetLastError(saved_error);
    ctx = saved;
    memory->SystemHeapFree(scratch);
    REXLOG_INFO("Native BSD UDP loopback / original XNet and Winsock startup / ABI / balanced cleanup: {}", ok ? "PASS" : "FAIL");
    REXLOG_INFO("Original 823CAC28 network link query / explicit offline console adapter / native BSD refs and last-error preserved: {}",ok?"PASS":"FAIL");
    return ok;
}
bool VerifySystemVersion(PPCContext& ctx, uint8_t* base) {
    const PPCContext saved = ctx;
    auto* memory = rex::Runtime::instance()->memory();
    const uint32_t scratch = memory->SystemHeapAlloc(32);
    if (!scratch) Stop("system version scratch allocation");
    memory->Fill(scratch, 32, 0xA5);
    ctx.r3.u64 = 0xFFFFFFFFFFFFFFFFull;
    ctx.r4.u32 = scratch;
    ctx.lr = 0x823CAA20;
    InvokeTitleImport("XamGetSystemVersion", ctx, base);
    const uint32_t version = ctx.r3.u32;
    bool ok = version == 0 && ctx.r4.u32 == scratch && ctx.lr == 0x823CAA20 &&
              ctx.r1.u64 == saved.r1.u64 && ctx.r13.u64 == saved.r13.u64 &&
              ctx.r30.u64 == saved.r30.u64 && ctx.r31.u64 == saved.r31.u64;
    InvokeTitleImport("XamGetSystemVersion", ctx, base);
    ok = (ctx.r3.u32 == version) && ok;
    const auto* bytes = memory->TranslateVirtual(scratch);
    for (unsigned i = 0; i < 32; ++i) ok = (bytes[i] == 0xA5) && ok;
    ctx = saved;
    memory->SystemHeapFree(scratch);
    REXLOG_INFO("Bound system version / SDK legacy profile / register and memory preservation: {}", ok ? "PASS" : "FAIL");
    REXLOG_INFO("Xam system compatibility version: {:08X}; newer dashboard exports remain unsupported", version);
    return ok;
}
bool VerifyNotifications(PPCContext& ctx, uint8_t* base) {
    auto* runtime = rex::Runtime::instance();
    auto* memory = runtime->memory();
    const PPCContext saved = ctx;
    const uint32_t scratch = memory->SystemHeapAlloc(32);
    if (!scratch) Stop("notification scratch allocation");
    memory->Fill(scratch, 32, 0xA5);
    auto* output = memory->TranslateVirtual<rex::be<uint32_t>*>(scratch);
    ctx.r3.u64 = 0x20; ctx.lr = 0x82F5FC28;
    __imp__sub_823C36C8(ctx, base);
    const uint32_t handle = ctx.r3.u32;
    auto listener = runtime->kernel_state()->object_table()->LookupObject<XNotifyListener>(handle);
    if (!listener) Stop("original notification wrapper returned invalid listener");
    bool ok = listener->mask() == 0x20 && listener->max_version() == 8 && ctx.lr == 0x82F5FC28;
    *memory->TranslateVirtual<rex::be<uint64_t>*>(scratch + 16) = 0;
    auto wait = [&] {
        ctx.r3.u32 = handle; ctx.r4.u32 = 1; ctx.r5.u32 = 0; ctx.r6.u32 = scratch + 16;
        InvokeTitleImport("NtWaitForSingleObjectEx", ctx, base);
        return ctx.r3.u32;
    };
    auto next = [&](uint32_t id, uint32_t parameter = UINT32_MAX) {
        ctx.r3.u32 = handle; ctx.r4.u32 = id; ctx.r5.u32 = scratch;
        ctx.r6.u32 = parameter == UINT32_MAX ? scratch + 4 : parameter;
        InvokeTitleImport("XNotifyGetNext", ctx, base);
        return ctx.r3.u32;
    };
    constexpr uint32_t first = (5u << 25) | 7;
    constexpr uint32_t second = (5u << 25) | 8;
    ok = (wait() == X_STATUS_TIMEOUT && next(0) == 0 && !output[0] && !output[1]) && ok;
    listener->EnqueueNotification((4u << 25) | 7, 1);
    listener->EnqueueNotification((5u << 25) | (9u << 16) | 7, 1);
    ok = (wait() == X_STATUS_TIMEOUT && next(0) == 0) && ok;
    listener->EnqueueNotification(first, 0x12345678);
    listener->EnqueueNotification(second, 0x87654321);
    ok = (wait() == X_STATUS_SUCCESS && next(second) == 1 && output[0] == second && output[1] == 0x87654321 &&
          wait() == X_STATUS_SUCCESS && next(0, 0) == 1 && output[0] == first &&
          wait() == X_STATUS_TIMEOUT) && ok;
    ctx.r3.u32 = handle;
    InvokeTitleImport("NtClose", ctx, base);
    ok = (ctx.r3.u32 == X_STATUS_SUCCESS && listener->handles().empty() &&
          !runtime->kernel_state()->object_table()->LookupObject<XNotifyListener>(handle)) && ok;
    runtime->kernel_state()->BroadcastNotification(first, 0xAA55AA55);
    uint32_t id = 0, data = 0;
    ok = !listener->DequeueNotification(&id, &data) && ok;
    ok = next(0) == 0 && !output[0] && !output[1] && ok;
    const auto* bytes = memory->TranslateVirtual(scratch);
    for (unsigned i = 8; i < 16; ++i) ok = (bytes[i] == 0xA5) && ok;
    for (unsigned i = 24; i < 32; ++i) ok = (bytes[i] == 0xA5) && ok;
    ok = ctx.r1.u64 == saved.r1.u64 && ctx.r13.u64 == saved.r13.u64 && ok;
    ctx = saved;
    memory->SystemHeapFree(scratch);
    REXLOG_INFO("Original notification listener / mask-version filters / queue / wait / close: {}", ok ? "PASS" : "FAIL");
    return ok;
}
bool VerifyXmaMmio(rex::Runtime& runtime) {
    auto* memory = runtime.memory();
    auto* base = memory->virtual_membase();
    constexpr uint32_t window = 0x7FEA0000;
    constexpr uint32_t next_context = window + 0x607 * sizeof(uint32_t);
    constexpr uint32_t current_context = window + 0x606 * sizeof(uint32_t);
    constexpr uint32_t physical_offset = next_context - 0x7F000000;
    const auto* raw_view = base + next_context;
    const auto* raw_physical = memory->physical_membase() + physical_offset;
    std::array<uint8_t, sizeof(uint32_t)> before{}, after{}, physical{};
    size_t length = 0;
    rex::memory::PageAccess view_access{}, physical_access{};
    bool ok = rex::memory::QueryProtect(const_cast<uint8_t*>(raw_view), length, view_access) &&
              view_access == rex::memory::PageAccess::kReadWrite &&
              rex::memory::QueryProtect(const_cast<uint8_t*>(raw_physical), length, physical_access) &&
              physical_access == rex::memory::PageAccess::kReadWrite;
    if (!ok) return false;
    std::memcpy(before.data(), raw_view, before.size());
    std::memcpy(physical.data(), raw_physical, physical.size());
    ok = physical == before;
    const uint32_t original = REX_MM_LOAD_U32(next_context);
    REX_MM_STORE_U32(next_context, __builtin_bswap32(19u));
    ok = (REX_MM_LOAD_U32(next_context) == __builtin_bswap32(19u) &&
          REX_MM_LOAD_U32(current_context) == __builtin_bswap32(19u) &&
          REX_MM_LOAD_U32(next_context) == __builtin_bswap32(20u)) && ok;
    REX_MM_STORE_U32(next_context, original);
    std::memcpy(after.data(), raw_view, after.size());
    std::memcpy(physical.data(), raw_physical, physical.size());
    ok = (after == before && physical == before) && ok;
    REXLOG_INFO("XMA MMIO dispatch / guest load-store macros / physical alias preservation: {}", ok ? "PASS" : "FAIL");
    return ok;
}
bool VerifyMultiWait(PPCContext& ctx, uint8_t* base, unsigned index) {
    auto* memory = rex::Runtime::instance()->memory();
    auto* kthread = XThread::GetCurrentThread()->guest_object<X_KTHREAD>();
    const PPCContext saved = ctx;
    const uint32_t scratch = memory->SystemHeapAlloc(32);
    if (!scratch) Stop("multiple wait scratch allocation");
    auto* handles = memory->TranslateVirtual<rex::be<uint32_t>*>(scratch);
    *memory->TranslateVirtual<rex::be<uint64_t>*>(scratch + 8) = 0;
    for (unsigned i = 0; i < 2; ++i) {
        ctx.r3.u32 = scratch + 4 * i; ctx.r4.u32 = 0; ctx.r5.u32 = 1; ctx.r6.u32 = 0;
        InvokeTitleImport("NtCreateEvent", ctx, base);
        if (ctx.r3.u32 != X_STATUS_SUCCESS || !handles[i]) Stop("multiple wait event creation");
    }
    auto notify = [&](unsigned i) {
        ctx.r3.u32 = handles[i]; ctx.r4.u32 = 0;
        InvokeTitleImport("NtSetEvent", ctx, base);
        if (ctx.r3.u32 != X_STATUS_SUCCESS) Stop("multiple wait event signaling");
    };
    auto wait = [&](uint32_t type, uint32_t alertable = 0, uint32_t count = 2) {
        ctx.r3.u32 = count; ctx.r4.u32 = scratch; ctx.r5.u32 = type;
        ctx.r6.u32 = 1; ctx.r7.u32 = alertable; ctx.r8.u32 = scratch + 8;
        InvokeTitleImport("NtWaitForMultipleObjectsEx", ctx, base);
        return ctx.r3.u32;
    };
    bool ok = wait(1) == X_STATUS_TIMEOUT;
    notify(1);
    ok = (wait(0) == X_STATUS_TIMEOUT && wait(1) == 1 && wait(1) == X_STATUS_TIMEOUT) && ok;
    notify(0); notify(1);
    ok = (wait(0) == X_STATUS_SUCCESS && wait(1) == X_STATUS_TIMEOUT) && ok;
    ok = (wait(1, 0, 65) == X_STATUS_INVALID_PARAMETER && wait(2) == X_STATUS_INVALID_PARAMETER) && ok;
    const uint32_t second = handles[1];
    handles[1] = handles[0];
    ok = (wait(0) == X_STATUS_INVALID_PARAMETER) && ok;
    handles[1] = 0xDEADBEEF;
    ok = (wait(1) == X_STATUS_INVALID_HANDLE) && ok;
    handles[1] = second;
    const int32_t initial = kthread->apc_disable_count;
    InvokeTitleImport("KeEnterCriticalRegion", ctx, base);
    ok = (kthread->apc_disable_count == initial - 1) && ok;
    InvokeTitleImport("KeEnterCriticalRegion", ctx, base);
    ok = (kthread->apc_disable_count == initial - 2) && ok;
    auto* marker = memory->TranslateVirtual<rex::be<uint32_t>*>(scratch + 16);
    *marker = 0;
    XThread::GetCurrentThread()->EnqueueApc(active_test->delay_apc, scratch + 16, 0x5555AAAA, 0xAAAABBBB);
    ok = (wait(1) == X_STATUS_TIMEOUT && *marker == 0) && ok;
    InvokeTitleImport("KeLeaveCriticalRegion", ctx, base);
    ok = (kthread->apc_disable_count == initial - 1) && ok;
    InvokeTitleImport("KeLeaveCriticalRegion", ctx, base);
    ok = (kthread->apc_disable_count == initial && wait(1, 1) == X_STATUS_USER_APC &&
          *marker == 0xFFFF1111 && wait(1, 1) == X_STATUS_TIMEOUT) && ok;
    for (unsigned i = 0; i < 2; ++i) {
        ctx.r3.u32 = handles[i]; InvokeTitleImport("NtClose", ctx, base);
        ok = (ctx.r3.u32 == X_STATUS_SUCCESS) && ok;
    }
    ctx = saved;
    memory->SystemHeapFree(scratch);
    REXLOG_INFO("Bound multiple wait / atomic wait-all / indices / alertable APC / nested critical regions: {} (worker {})",
                ok ? "PASS" : "FAIL", index);
    return ok;
}
bool VerifyControllerAndThreadName(PPCContext& ctx, uint8_t* base, unsigned index) {
    using namespace rex::input;
    auto* memory = rex::Runtime::instance()->memory();
    auto* thread = XThread::GetCurrentThread();
    const PPCContext saved = ctx;
    const uint32_t scratch = memory->SystemHeapAlloc(160);
    if (!scratch) Stop("controller preflight scratch allocation");
    memory->Fill(scratch, 160, 0xA5);
    const auto* bytes = memory->TranslateVirtual(scratch);
    bool ok = true;
    auto check = [&](bool condition, const char* stage) {
        if (!condition) REXLOG_ERROR("Controller and thread name test failed: {} worker={} r3={:08X}",
                                     stage, index, ctx.r3.u32);
        ok = condition && ok;
    };
    auto input = [&](const char* name, uint32_t player, uint32_t flags, uint32_t output) {
        ctx.r3.u32 = player; ctx.r4.u32 = flags; ctx.r5.u32 = output;
        InvokeTitleImport(name, ctx, base);
        return ctx.r3.u32;
    };
    check(input("XamInputGetCapabilities", 0, 1, 0) == X_ERROR_BAD_ARGUMENTS, "null capabilities buffer");
    check(input("XamInputGetCapabilities", 4, 1, scratch + 8) == X_ERROR_DEVICE_NOT_CONNECTED,
          "out-of-range controller index");
    check(input("XamInputGetState", 0, 2, scratch + 32) == X_ERROR_DEVICE_NOT_CONNECTED,
          "non-gamepad filter");
    check(input("XamInputSetState", 0, 0, 0) == X_ERROR_BAD_ARGUMENTS, "null vibration buffer");
    check(input("XamInputGetKeystrokeEx", 0, 1, scratch + 56) == X_ERROR_BAD_ARGUMENTS,
          "null keystroke user pointer");
    auto* selected = memory->TranslateVirtual<rex::be<uint32_t>*>(scratch + 80);
    *selected = 4;
    check(input("XamInputGetKeystrokeEx", scratch + 80, 1, scratch + 56) == X_ERROR_DEVICE_NOT_CONNECTED &&
          uint32_t(*selected) == 4, "disconnected keystroke preserves index");
    for (unsigned i = 0; i < 80; ++i) check(bytes[i] == 0xA5, "error paths preserve guest output");
    const auto capabilities = input("XamInputGetCapabilities", 0, 1, scratch + 8);
    const auto state = input("XamInputGetState", 0, 1, scratch + 32);
    check(capabilities == X_ERROR_SUCCESS || capabilities == X_ERROR_DEVICE_NOT_CONNECTED, "live capabilities status");
    check(state == X_ERROR_SUCCESS || state == X_ERROR_DEVICE_NOT_CONNECTED, "live state status");
    if (capabilities == X_ERROR_SUCCESS) {
        const auto* caps = memory->TranslateVirtual<const X_INPUT_CAPABILITIES*>(scratch + 8);
        check(caps->type == 1 && caps->sub_type == 1 && uint16_t(caps->gamepad.buttons) == 0xF3FF &&
              caps->gamepad.left_trigger == 255 && caps->gamepad.right_trigger == 255,
              "gamepad capability layout and button mask");
    }
    if (state == X_ERROR_SUCCESS) {
        const auto* data = memory->TranslateVirtual<const X_INPUT_STATE*>(scratch + 32);
        check(uint32_t(data->packet_number) != 0 && !(uint16_t(data->gamepad.buttons) & ~0xF3FF),
              "live packet and supported buttons");
    }
    for (unsigned i = 0; i < 80; ++i)
        if (!(i >= 8 && i < 28) && !(i >= 32 && i < 48))
            check(bytes[i] == 0xA5, "live calls preserve surrounding bytes");

    const char name[] = "ufc3-guest-name-probe";
    std::memcpy(memory->TranslateVirtual(scratch + 96), name, sizeof(name));
    ctx.r3.u32 = thread->thread_id(); ctx.r4.u32 = scratch + 96; ctx.lr = 0x823C7E68;
    __imp__sub_827A7120(ctx, base);
    check(thread->thread()->name().starts_with(name) && ctx.lr == 0x823C7E68 &&
          ctx.r1.u64 == saved.r1.u64 && ctx.r13.u64 == saved.r13.u64,
          "original thread name notification");
    ctx = saved;
    memory->SystemHeapFree(scratch);
    REXLOG_INFO("Bound controller capability/state ABI and original 406D1388 thread naming: {} (worker {}, HID caps={}, state={})",
                ok ? "PASS" : "FAIL", index, capabilities, state);
    return ok;
}
bool VerifyThreadLookup(PPCContext& ctx, uint8_t* base, unsigned index) {
    auto* runtime = rex::Runtime::instance();
    auto* memory = runtime->memory();
    auto* thread = XThread::GetCurrentThread();
    const PPCContext saved = ctx;
    const uint32_t scratch = memory->SystemHeapAlloc(64);
    if (!scratch) Stop("thread ID lookup scratch allocation");
    memory->Fill(scratch, 64, 0xA5);
    auto* words = memory->TranslateVirtual<rex::be<uint32_t>*>(scratch);
    const uint32_t current = thread->guest_object();
    const uint32_t current_handle = thread->handle();
    bool ok = true;
    auto check = [&](bool condition, const char* stage) {
        if (!condition) REXLOG_ERROR("Thread lookup test failed: {} worker={} r3={:08X}", stage, index, ctx.r3.u32);
        ok = condition && ok;
    };
    auto lookup = [&](uint32_t id, uint32_t output) {
        ctx.r3.u32 = id; ctx.r4.u32 = output;
        InvokeTitleImport("ObLookupThreadByThreadId", ctx, base); return ctx.r3.u32;
    };
    auto open = [&](uint32_t object, uint32_t output) {
        ctx.r3.u32 = object; ctx.r4.u32 = output;
        InvokeTitleImport("ObOpenObjectByPointer", ctx, base); return ctx.r3.u32;
    };
    check(lookup(UINT32_MAX, scratch + 8) == X_STATUS_NOT_FOUND && words[2] == 0xA5A5A5A5,
          "missing thread ID preserves output");
    check(lookup(thread->thread_id(), 0) == X_STATUS_INVALID_PARAMETER &&
          lookup(thread->thread_id(), scratch + 9) == X_STATUS_INVALID_PARAMETER, "invalid output pointers");
    check(lookup(thread->thread_id(), scratch + 8) == X_STATUS_SUCCESS && words[2] == current,
          "thread ID resolves exact current KTHREAD");
    if (words[2] == current) {
        ctx.r3.u32 = current; InvokeTitleImport("ObDereferenceObject", ctx, base);
    }
    ctx.r3.u32 = 0; ctx.r4.u32 = 0; ctx.r5.u32 = thread->thread_id(); ctx.lr = 0x82F5FC28;
    __imp__sub_823C3BE8(ctx, base);
    check(ctx.r3.u32 == current_handle && ctx.lr == 0x82F5FC28 && ctx.r1.u64 == saved.r1.u64,
          "original lookup/open/dereference helper");
    if (ctx.r3.u32 == current_handle) {
        ctx.r3.u32 = current_handle; InvokeTitleImport("NtClose", ctx, base);
        check(ctx.r3.u32 == X_STATUS_SUCCESS &&
              runtime->kernel_state()->object_table()->LookupObject<XThread>(current_handle).get() == thread,
              "closing opened reference preserves base thread handle");
    }
    check(open(0x7F000000, scratch + 12) == X_STATUS_INVALID_HANDLE && words[3] == 0xA5A5A5A5,
          "unregistered native pointer preserves output");
    check(open(current, 0) == X_STATUS_INVALID_PARAMETER, "null opened-handle output");

    // A disposable object proves there is no leaked handle reference after
    // close -> native dereference -> close of the opened reference.
    ctx.r3.u32 = scratch; ctx.r4.u32 = 0; ctx.r5.u32 = 0; ctx.r6.u32 = 1;
    InvokeTitleImport("NtCreateSemaphore", ctx, base);
    if (ctx.r3.u32 != X_STATUS_SUCCESS) Stop("thread lookup reference-lifetime semaphore");
    const uint32_t handle = words[0];
    const uint32_t type = runtime->kernel_state()->GetKernelGuestGlobals() + offsetof(KernelGuestGlobals, ExSemaphoreObjectType);
    ctx.r3.u32 = handle; ctx.r4.u32 = type; ctx.r5.u32 = scratch + 4;
    InvokeTitleImport("ObReferenceObjectByHandle", ctx, base);
    const uint32_t object = words[1];
    if (ctx.r3.u32 != X_STATUS_SUCCESS || !object) Stop("thread lookup pinned semaphore object");
    check(open(object, scratch + 12) == X_STATUS_SUCCESS && words[3] == handle, "open registered native object");
    ctx.r3.u32 = handle; InvokeTitleImport("NtClose", ctx, base);
    ctx.r3.u32 = object; InvokeTitleImport("ObDereferenceObject", ctx, base);
    check(bool(runtime->kernel_state()->object_table()->LookupObject<XSemaphore>(handle)),
          "opened reference survives closing original and native reference");
    ctx.r3.u32 = handle; InvokeTitleImport("NtClose", ctx, base);
    check(ctx.r3.u32 == X_STATUS_SUCCESS &&
          !runtime->kernel_state()->object_table()->LookupObject<XSemaphore>(handle),
          "final opened reference retires object-table entry");

    const int32_t priority = thread->priority();
    for (const int32_t value : {2, -16, 16, priority}) {
        ctx.r3.u32 = current; ctx.r4.s32 = value;
        InvokeTitleImport("KeSetBasePriorityThread", ctx, base);
        ctx.r3.u32 = current; InvokeTitleImport("KeQueryBasePriorityThread", ctx, base);
        check(ctx.r3.s32 == value, "query returns requested guest base-priority increment");
        ctx.r3.u32 = current_handle; ctx.lr = 0x82F5FC28;
        __imp__sub_823C3CD8(ctx, base);
        check(ctx.r3.s32 == (value == 16 ? 15 : value == -16 ? -15 : value) &&
              ctx.lr == 0x82F5FC28 && ctx.r1.u64 == saved.r1.u64, "original priority helper normalizes boundary values");
    }
    ctx.r3.u32 = 0; InvokeTitleImport("KeQueryBasePriorityThread", ctx, base);
    check(ctx.r3.u32 == 0, "null priority query is safe");
    const auto* bytes = memory->TranslateVirtual(scratch);
    for (unsigned i = 16; i < 64; ++i) check(bytes[i] == 0xA5, "thread lookup output canary");
    check(ctx.r1.u64 == saved.r1.u64 && ctx.r13.u64 == saved.r13.u64, "thread lookup stack/PCR preservation");
    ctx = saved; memory->SystemHeapFree(scratch);
    REXLOG_INFO("Thread ID lookup / original open-pointer helper / balanced references / original guest priority query: {} (worker {})",
                ok ? "PASS" : "FAIL", index);
    return ok;
}
bool VerifyThreadObjects(PPCContext& ctx, uint8_t* base, unsigned index) {
    auto* runtime = rex::Runtime::instance();
    auto* memory = runtime->memory();
    auto* thread = XThread::GetCurrentThread();
    const PPCContext saved = ctx;
    const uint32_t scratch = memory->SystemHeapAlloc(64);
    if (!scratch) Stop("thread object test scratch allocation");
    memory->Fill(scratch, 64, 0xA5);
    auto* words = memory->TranslateVirtual<rex::be<uint32_t>*>(scratch);
    const uint32_t globals = runtime->kernel_state()->GetKernelGuestGlobals();
    const uint32_t thread_type = globals + offsetof(KernelGuestGlobals, ExThreadObjectType);
    const uint32_t semaphore_type = globals + offsetof(KernelGuestGlobals, ExSemaphoreObjectType);
    bool ok = true;
    auto check = [&](bool condition, const char* stage) {
        if (!condition) REXLOG_ERROR("Thread object test failed: {} worker={} r3={:08X}", stage, index, ctx.r3.u32);
        ok = condition && ok;
    };
    auto reference = [&](uint32_t handle, uint32_t type, uint32_t output) {
        ctx.r3.u32 = handle; ctx.r4.u32 = type; ctx.r5.u32 = output;
        InvokeTitleImport("ObReferenceObjectByHandle", ctx, base);
        return ctx.r3.u32;
    };
    auto dereference = [&](uint32_t object) {
        ctx.r3.u32 = object;
        InvokeTitleImport("ObDereferenceObject", ctx, base);
    };
    auto wait = [&](uint32_t object, uint64_t ticks) {
        *memory->TranslateVirtual<rex::be<uint64_t>*>(scratch + 24) = ticks;
        ctx.r3.u32 = object; ctx.r4.u32 = 0; ctx.r5.u32 = 0; ctx.r6.u32 = 0;
        ctx.r7.u32 = scratch + 24;
        InvokeTitleImport("KeWaitForSingleObject", ctx, base);
        return ctx.r3.u32;
    };
    ctx.r3.u32 = scratch; ctx.r4.u32 = 0; ctx.r5.u32 = 1; ctx.r6.u32 = 4096;
    InvokeTitleImport("NtCreateSemaphore", ctx, base);
    if (ctx.r3.u32 != X_STATUS_SUCCESS || !words[0]) Stop("thread object test semaphore");
    const uint32_t semaphore = words[0];
    check(reference(semaphore, thread_type, scratch + 4) == X_STATUS_OBJECT_TYPE_MISMATCH &&
          words[1] == 0xA5A5A5A5, "wrong object type preserves output");
    check(reference(semaphore, semaphore_type, 0) == X_STATUS_INVALID_PARAMETER, "null reference output");
    ctx.r3.u32 = semaphore; ctx.lr = 0x823C7E68;
    __imp__sub_823CC5B8(ctx, base);
    const uint32_t semaphore_object = ctx.r3.u32;
    auto sem = runtime->kernel_state()->object_table()->LookupObject<XObject>(semaphore);
    check(sem && semaphore_object && sem->guest_object() == semaphore_object &&
          ctx.lr == 0x823C7E68 && ctx.r1.u64 == saved.r1.u64, "original semaphore object helper");
    sem.reset();
    ctx.r3.u32 = semaphore;
    InvokeTitleImport("NtClose", ctx, base);
    check(ctx.r3.u32 == X_STATUS_SUCCESS, "close original semaphore handle");
    if (semaphore_object) {
        check(wait(semaphore_object, 0) == X_STATUS_SUCCESS, "native wait after close with retained reference");
        check(wait(semaphore_object, rex::chrono::Clock::QueryGuestSystemTime() - 1) == X_STATUS_TIMEOUT,
              "native wait consumes exactly one permit");
        dereference(semaphore_object);
    }
    check(reference(semaphore, semaphore_type, scratch + 4) == X_STATUS_INVALID_HANDLE &&
          words[1] == 0xA5A5A5A5, "semaphore handle retired after dereference");
    check(wait(0, 0) == X_STATUS_INVALID_HANDLE, "null native wait object");
    dereference(0x7F000000);

    const uint32_t current = thread->guest_object();
    check(reference(0xFFFFFFFE, thread_type, scratch + 8) == X_STATUS_SUCCESS &&
          words[2] == current, "pseudo handle resolves current thread");
    // The Xbox has six logical CPUs. The runtime records the chosen Xbox
    // index in the guest state while Horizon schedules on its allowed cores.
    const uint32_t cpu = thread->active_cpu();
    const uint32_t other_cpu = (cpu + 1) % 6;
    auto affinity = [&](uint32_t mask) {
        ctx.r3.u32 = current; ctx.r4.u32 = mask; ctx.r5.u32 = scratch + 12;
        InvokeTitleImport("KeSetAffinityThread", ctx, base);
        return ctx.r3.u32;
    };
    check(affinity(0x40) == X_STATUS_INVALID_PARAMETER && words[3] == 0xA5A5A5A5,
          "invalid affinity leaves old mask untouched");
    check(affinity(1u << other_cpu) == X_STATUS_SUCCESS && words[3] == (1u << cpu) &&
          thread->active_cpu() == other_cpu, "set guest affinity and return old mask");
    check(affinity(1u << cpu) == X_STATUS_SUCCESS && words[3] == (1u << other_cpu) &&
          thread->active_cpu() == cpu, "restore original affinity");
    const int32_t old_priority = thread->priority();
    auto priority = [&](int32_t increment) {
        ctx.r3.u32 = current; ctx.r4.s32 = increment;
        InvokeTitleImport("KeSetBasePriorityThread", ctx, base);
        return ctx.r3.s32;
    };
    check(priority(2) == old_priority && thread->priority() == 2, "set guest base priority");
    check(priority(old_priority) == 2 && thread->priority() == old_priority, "restore guest base priority");
    if (words[2] == current) dereference(current);
    const auto* bytes = memory->TranslateVirtual(scratch);
    for (unsigned i = 0; i < 64; ++i)
        if ((i >= 16 && i < 24) || i >= 32) check(bytes[i] == 0xA5, "scratch canary");
    check(ctx.r1.u64 == saved.r1.u64 && ctx.r13.u64 == saved.r13.u64, "PPC stack and PCR");
    ctx = saved;
    memory->SystemHeapFree(scratch);
    REXLOG_INFO("Bound original semaphore object reference / native wait and release / worker affinity and priority: {} (worker {})",
                ok ? "PASS" : "FAIL", index);
    return ok;
}
bool VerifyPhysicalImports(PPCContext& ctx, uint8_t* base, unsigned index) {
    auto* memory = rex::Runtime::instance()->memory();
    const PPCContext saved = ctx;
    std::array<rex::memory::BaseHeap*, 4> heaps{{memory->GetPhysicalHeap(),
        memory->LookupHeapByType(true, 0x1000), memory->LookupHeapByType(true, 0x10000),
        memory->LookupHeapByType(true, 0x1000000)}};
    std::array<uint32_t, 4> initial_pages{};
    for (unsigned i = 0; i < heaps.size(); ++i) initial_pages[i] = heaps[i]->GetUnreservedPageCount();
    bool ok = true;
    auto check = [&](bool passed, const char* stage) {
        if (!passed) REXLOG_ERROR("Physical import test failed: {} worker={} r3={:08X}", stage, index, ctx.r3.u32);
        ok = passed && ok;
    };
    auto query = [&](const char* name, uint32_t address) {
        ctx.r3.u32 = address; InvokeTitleImport(name, ctx, base); return ctx.r3.u32;
    };
    auto allocate = [&](uint32_t size, uint32_t protect, uint32_t low, uint32_t high, uint32_t align) {
        ctx.r3.u32 = 0; ctx.r4.u32 = size; ctx.r5.u32 = protect;
        ctx.r6.u32 = low; ctx.r7.u32 = high; ctx.r8.u32 = align;
        InvokeTitleImport("MmAllocatePhysicalMemoryEx", ctx, base); return ctx.r3.u32;
    };
    auto release = [&](uint32_t address) {
        ctx.r3.u32 = 0; ctx.r4.u32 = address; InvokeTitleImport("MmFreePhysicalMemory", ctx, base);
    };
    struct Case { uint32_t size, protect, align, low, high, expected_size, expected_view; bool original; };
    const uint32_t window = 0x04000000 + index * 0x100000;
    const Case cases[] = {
        {0x2001,4,0,0,0xFFFFFFFF,0x3000,0xE0000000,false},
        {1,4,0x4000,0,0xFFFFFFFF,0x1000,0xE0000000,false},
        {0x2001,4,0x4000,window+3,window+0xBFFE,0x3000,0xE0000000,false},
        {0x10001,0x20000404,0,0,0xFFFFFFFF,0x20000,0xA0000000,false},
        {0x1000,0x80000004,0,0,0xFFFFFFFF,0x1000000,0xC0000000,false},
        {0x1000,0x204,0,0,0xFFFFFFFF,0x1000,0xE0000000,false},
        {0x100000,4,32,0,0xFFFFFFFF,0x100000,0xE0000000,true},
    };
    for (const auto& item : cases) {
        uint32_t address;
        if (item.original) {
            ctx = saved; ctx.r3.u32 = item.size; ctx.r4.u32 = 0xFFFFFFFF;
            ctx.r5.u32 = item.align; ctx.r6.u32 = item.protect; ctx.lr = 0x823C7E68;
            __imp__sub_823C75B0(ctx, base); address = ctx.r3.u32;
            check(ctx.r1.u32 == saved.r1.u32 && ctx.r13.u32 == saved.r13.u32 &&
                  ctx.r31.u64 == saved.r31.u64 && ctx.lr == 0x823C7E68, "original 823C75B0 stack and registers");
        } else address = allocate(item.size, item.protect, item.low, item.high, item.align);
        if (!address) { check(false, "allocation returned null"); continue; }
        const uint32_t physical = query("MmGetPhysicalAddress", address);
        const uint32_t size = query("MmQueryAllocationSize", address);
        const uint32_t alignment = item.align ? item.align :
            (item.expected_view == 0xC0000000 ? 0x1000000 : (item.expected_view == 0xA0000000 ? 0x10000 : 0x1000));
        const bool valid = (address & 0xE0000000) == item.expected_view &&
            size == item.expected_size && physical >= item.low &&
            uint64_t(physical) + size - 1 <= item.high && physical % alignment == 0 &&
            uint64_t(physical) + size <= 0x20000000;
        check(valid, "view, physical alignment, rounded size and inclusive range");
        check(query("MmQueryAddressProtect", address) == (item.protect & 0xFFFF), "guest protection/cache metadata");
        check(query("MmQueryAllocationSize", address + item.expected_size - 1) == item.expected_size,
              "size queried inside allocation");
        MemoryInfo host{}; u32 host_page = 0;
        check(R_SUCCEEDED(svcQueryMemory(&host, &host_page, reinterpret_cast<uintptr_t>(memory->TranslateVirtual(address)))) &&
              (host.perm & Perm_Rw) == Perm_Rw, "real mapped RW pages");
        if (valid && physical >= 0x1000 && uint64_t(physical) + size <= 0x1FD01000) {
            for (uint32_t offset : {0u, item.expected_size / 2, item.expected_size - 4}) {
                const uint32_t pattern = 0xA35C0000 ^ offset ^ index;
                *memory->TranslateVirtual<rex::be<uint32_t>*>(address + offset) = pattern;
                check(uint32_t(*memory->TranslatePhysical<rex::be<uint32_t>*>(physical + offset)) == pattern &&
                      uint32_t(*memory->TranslateVirtual<rex::be<uint32_t>*>(0xA0000000 + physical + offset)) == pattern &&
                      uint32_t(*memory->TranslateVirtual<rex::be<uint32_t>*>(0xC0000000 + physical + offset)) == pattern &&
                      uint32_t(*memory->TranslateVirtual<rex::be<uint32_t>*>(0xE0000000 + physical - 0x1000 + offset)) == pattern,
                      "canonical physical backing and A/C/E aliases");
            }
        }
        if (item.original) {
            // Invalid/interior releases must leave this live region allocated.
            release(address + 32); release(0); release(0x7F000000);
            check(query("MmQueryAllocationSize", address) == item.expected_size, "invalid release preserves live region");
        }
        release(address);
        check(query("MmQueryAllocationSize", address) == 0 && query("MmQueryAddressProtect", address) == 0,
              "child allocation released");
        uint32_t parent_size = ~0u;
        check(memory->GetPhysicalHeap()->QuerySize(physical, &parent_size) && parent_size == 0, "parent allocation released");
        release(address); // duplicate release cannot underflow the page table.
    }
    struct Bad { uint32_t size, protect, low, high, align; };
    const Bad bad[] = {
        {0,4,0,0xFFFFFFFF,0}, {0xFFFFFFFF,4,0,0xFFFFFFFF,0},
        {4096,0,0,0xFFFFFFFF,0}, {4096,6,0,0xFFFFFFFF,0},
        {4096,0xA0000004,0,0xFFFFFFFF,0}, {4096,0x604,0,0xFFFFFFFF,0},
        {4096,4,0,0xFFFFFFFF,3}, {4096,4,0x10000,0xFFFF,0},
        {4096,4,0x20000000,0xFFFFFFFF,0}, {4096,4,window,window+4094,0},
        {4096,4,window+1,window+4095,0}, {4096,0x1004,0,0xFFFFFFFF,0},
    };
    for (const auto& item : bad) {
        const uint32_t address = allocate(item.size, item.protect, item.low, item.high, item.align);
        check(address == 0, "invalid request rejected");
        if (address) release(address);
    }
    const uint32_t low = 0x06000000 + index * 0x10000;
    const uint32_t first = allocate(4096, 4, low, low + 4095, 4096);
    check(first != 0, "single-page constrained range");
    const uint32_t second = allocate(4096, 4, low, low + 4095, 4096);
    check(second == 0, "occupied range reports failure without abort");
    if (second) release(second);
    if (first) {
        release(first);
        const uint32_t reused = allocate(4096, 4, low, low + 4095, 4096);
        check(reused == first, "released range reused");
        if (reused) release(reused);
    }
    for (uint32_t address : {0x7F000000u, 0xFFFFFFFFu})
        check(query("MmQueryAllocationSize", address) == 0 && query("MmQueryAddressProtect", address) == 0 &&
              query("MmGetPhysicalAddress", address) == 0, "invalid query address");
    for (unsigned i = 0; i < heaps.size(); ++i)
        check(heaps[i]->GetUnreservedPageCount() == initial_pages[i], "parent and child page counts restored");
    ctx = saved;
    REXLOG_INFO("Bound physical allocation / 4K-64K-16M pages / inclusive ranges and alignment / A-C-E aliases / release and exhaustion / original 823C75B0: {} (worker {}, 7 allocation cases, 12 invalid)",
                ok ? "PASS" : "FAIL", index);
    return ok;
}
bool VerifyStringInitializers(PPCContext& ctx, uint8_t* base, unsigned index) {
    auto* memory = rex::Runtime::instance()->memory();
    const PPCContext saved = ctx;
    constexpr uint32_t size = 0x11000, descriptor = 16, object = 64, payload = 128;
    const uint32_t scratch = memory->SystemHeapAlloc(size);
    if (!scratch) Stop("string initializer scratch allocation");
    auto* bytes = memory->TranslateVirtual<uint8_t*>(scratch);
    struct Case { bool wide, null_source; uint32_t count; uint16_t length, maximum; unsigned pattern; };
    // Literal reference results: lengths exclude NUL, maxima include it.
    // Pattern 1 includes high bytes / a UTF-16 surrogate pair; pattern 2 has an embedded NUL.
    constexpr Case cases[] = {
        {false,true,0,0,0,0}, {false,false,0,0,1,0},
        {false,false,5,5,6,1}, {false,false,5,2,3,2},
        {false,false,65533,65533,65534,0}, {false,false,65534,65534,65535,0},
        {false,false,65535,65534,65535,0}, {false,false,65536,65534,65535,0},
        {true,true,0,0,0,0}, {true,false,0,0,2,0},
        {true,false,4,8,10,1}, {true,false,4,2,4,2},
        {true,false,32765,65530,65532,0}, {true,false,32766,65532,65534,0},
        {true,false,32767,65532,65534,0}, {true,false,32768,65532,65534,0},
    };
    auto put16 = [](uint8_t* p, uint16_t v) { p[0] = v >> 8; p[1] = v; };
    auto put32 = [](uint8_t* p, uint32_t v) { p[0] = v >> 24; p[1] = v >> 16; p[2] = v >> 8; p[3] = v; };
    bool ok = true;
    unsigned case_index = 0;
    for (const auto& item : cases) {
        std::memset(bytes, 0xA5, size);
        if (item.wide) {
            for (uint32_t i = 0; i < item.count; ++i) put16(bytes + payload + i * 2, 0x0041);
            put16(bytes + payload + item.count * 2, 0);
            if (item.pattern == 1) {
                constexpr uint16_t units[] = {0x0041,0x0100,0xD83D,0xDE00};
                for (unsigned i = 0; i < 4; ++i) put16(bytes + payload + i * 2, units[i]);
            } else if (item.pattern == 2) put16(bytes + payload + 2, 0);
        } else {
            std::memset(bytes + payload, 'A', item.count);
            bytes[payload + item.count] = 0;
            if (item.pattern == 1) { bytes[payload + 1] = 0xE9; bytes[payload + 4] = 0xFF; }
            else if (item.pattern == 2) bytes[payload + 2] = 0;
        }
        const uint32_t source = item.null_source ? 0 : scratch + payload;
        std::vector<uint8_t> expected(bytes, bytes + size);
        put16(expected.data() + descriptor, item.length);
        put16(expected.data() + descriptor + 2, item.maximum);
        put32(expected.data() + descriptor + 4, source);
        ctx = saved; ctx.r3.u32 = scratch + descriptor; ctx.r4.u32 = source;
        InvokeTitleImport(item.wide ? "RtlInitUnicodeString" : "RtlInitAnsiString", ctx, base);
        const bool matched = std::memcmp(bytes, expected.data(), size) == 0 &&
            ctx.r1.u64 == saved.r1.u64 && ctx.r13.u64 == saved.r13.u64 && ctx.lr == saved.lr;
        if (!matched) REXLOG_ERROR("Counted string test mismatch: case={} wide={} worker={}", case_index, item.wide, index);
        ok = matched && ok;
        ++case_index;
    }
    // Execute the exact retail helper and immutable image string seen at the
    // 0.23 stop, then check its 12-byte object attributes and 8-byte descriptor.
    std::memset(bytes, 0xA5, size);
    constexpr uint32_t original_source = 0x820127B4; // Retail image address; never a version number.
    constexpr char original_name[] = "AppMainThreadEvent";
    ok = std::memcmp(memory->TranslateVirtual(original_source), original_name, sizeof(original_name)) == 0 && ok;
    std::vector<uint8_t> expected(bytes, bytes + size);
    put16(expected.data() + descriptor, 18);
    put16(expected.data() + descriptor + 2, 19);
    put32(expected.data() + descriptor + 4, original_source);
    put32(expected.data() + object, 0xFFFFFFFC);
    put32(expected.data() + object + 4, scratch + descriptor);
    put32(expected.data() + object + 8, 128);
    ctx = saved; ctx.r3.u32 = scratch + object; ctx.r4.u32 = scratch + descriptor;
    ctx.r5.u32 = original_source; ctx.lr = 0x823C7E68;
    __imp__sub_823C90F8(ctx, base);
    const bool original_ok = ctx.r3.u32 == scratch + object && ctx.r1.u64 == saved.r1.u64 &&
        ctx.r13.u64 == saved.r13.u64 && ctx.r30.u64 == saved.r30.u64 &&
        ctx.r31.u64 == saved.r31.u64 && ctx.lr == 0x823C7E68 &&
        std::memcmp(bytes, expected.data(), size) == 0 &&
        std::memcmp(memory->TranslateVirtual(original_source), original_name, sizeof(original_name)) == 0;
    if (!original_ok) REXLOG_ERROR("Original counted string helper 823C90F8 failed (worker {})", index);
    ok = original_ok && ok;
    ctx = saved;
    memory->SystemHeapFree(scratch);
    REXLOG_INFO("Bound ANSI and BE UTF16 initializers / borrowed pointer / null and empty / 16bit limits / source and canaries / original 823C90F8: {} (worker {}, 16 cases)",
                ok ? "PASS" : "FAIL", index);
    return ok;
}
bool VerifyContentQueries(PPCContext& ctx, uint8_t* base, unsigned index) {
    auto* memory = rex::Runtime::instance()->memory();
    auto* thread = XThread::GetCurrentThread();
    auto* kthread = thread->guest_object<X_KTHREAD>();
    const uint32_t saved_error = kthread->last_error;
    const PPCContext saved = ctx;
    const uint32_t scratch = memory->SystemHeapAlloc(512);
    if (!scratch) Stop("content query scratch allocation");
    memory->Fill(scratch, 512, 0xA5);
    auto read = [&](uint32_t offset) { return uint32_t(*memory->TranslateVirtual<rex::be<uint32_t>*>(scratch + offset)); };
    auto write = [&](uint32_t offset, uint32_t value) { *memory->TranslateVirtual<rex::be<uint32_t>*>(scratch + offset) = value; };
    write(8, 0); write(12, 0);
    std::strcpy(memory->TranslateVirtual<char*>(scratch + 320), "__ufc3_probe__");
    ctx.r3.u32 = scratch; ctx.r4.u32 = 0; ctx.r5.u32 = 0; ctx.r6.u32 = 0;
    InvokeTitleImport("NtCreateEvent", ctx, base);
    if (ctx.r3.u32 != X_STATUS_SUCCESS || !read(0)) Stop("content completion event creation");
    const uint32_t event = read(0);
    std::array<uint8_t, 512> snapshot{};
    std::memcpy(snapshot.data(), memory->TranslateVirtual(scratch), snapshot.size());
    auto wait = [&] {
        ctx.r3.u32 = event; ctx.r4.u32 = 0; ctx.r5.u32 = 0; ctx.r6.u32 = scratch + 8;
        InvokeTitleImport("NtWaitForSingleObjectEx", ctx, base); return ctx.r3.u32;
    };
    auto reset = [&] {
        ctx.r3.u32 = event; InvokeTitleImport("NtClearEvent", ctx, base);
        if (ctx.r3.u32 != X_STATUS_SUCCESS) Stop("content completion event reset");
        memory->Fill(scratch + 64, sizeof(XAM_OVERLAPPED), 0);
        write(64, 0xA5A5A5A5); write(68, 0xA5A5A5A5); write(88, 0xA5A5A5A5);
        write(76, event);
    };
    auto completion = [&](uint32_t result, uint32_t length) {
        return read(64) == result && read(68) == length && read(72) == XThread::GetCurrentThreadHandle() &&
            read(76) == event && read(80) == 0 && read(84) == 0 && read(88) == result;
    };
    bool ok = true;
    auto check = [&](bool passed, const char* stage) {
        if (!passed)
            REXLOG_ERROR("Content query test {} failed: r3={:08X} mask={:08X} result={:08X} length={:08X} context={:08X} event={:08X} extended={:08X} last_error={}",
                stage, ctx.r3.u32, read(32), read(64), read(68), read(72), read(76), read(88), uint32_t(kthread->last_error));
        ok = passed && ok;
    };
    ctx.r3.u32 = scratch + 32; ctx.r4.u32 = 0;
    InvokeTitleImport("XamContentGetLicenseMask", ctx, base);
    check(ctx.r3.u32 == 0 && read(32) == 0, "license sync");
    ctx.r3.u32 = 0; ctx.r4.u32 = 0;
    InvokeTitleImport("XamContentGetLicenseMask", ctx, base);
    check(ctx.r3.u32 == 87, "license null output");
    ctx.r3.u32 = scratch + 32; ctx.r4.u32 = 0; ctx.lr = 0x823C7E68;
    __imp__sub_823C37D0(ctx, base);
    check(ctx.r3.u32 == 0 && read(32) == 0 && ctx.r1.u32 == saved.r1.u32 && ctx.lr == 0x823C7E68, "original license wrapper");
    reset();
    ctx.r3.u32 = scratch + 32; ctx.r4.u32 = scratch + 64;
    InvokeTitleImport("XamContentGetLicenseMask", ctx, base);
    check(ctx.r3.u32 == 997 && read(32) == 0 && completion(0, 0), "license completion");
    check(wait() == X_STATUS_SUCCESS, "license event");
    for (const char* name : {"XMsgStartIORequest", "XMsgStartIORequestEx"}) {
        reset();
        ctx.r3.u32 = 0xFE; ctx.r4.u32 = 0x20021; ctx.r5.u32 = 0;
        ctx.r6.u32 = scratch + 128; ctx.r7.u32 = 76; ctx.r8.u32 = 0;
        InvokeTitleImport(name, ctx, base);
        check(ctx.r3.u32 == 0x80070057 && uint32_t(kthread->last_error) == 1168, name);
        check(wait() == X_STATUS_TIMEOUT, "sync message event remains clear");
        reset();
        ctx.r3.u32 = 0xFE; ctx.r4.u32 = 0x20021; ctx.r5.u32 = scratch + 64;
        ctx.r6.u32 = scratch + 128; ctx.r7.u32 = 76; ctx.r8.u32 = 0;
        InvokeTitleImport(name, ctx, base);
        check(ctx.r3.u32 == 997 && uint32_t(kthread->last_error) == 0 && completion(0x80070057, 0xFFFFFFFF), name);
        check(wait() == X_STATUS_SUCCESS, "message completion event");
    }
    reset();
    ctx.r3.u32 = 0xFE; ctx.r4.u32 = 0x20021; ctx.r5.u32 = scratch + 64;
    ctx.r6.u32 = scratch + 128; ctx.r7.u32 = 76; ctx.r8.u32 = 0xFEE10000;
    InvokeTitleImport("XMsgStartIORequestEx", ctx, base);
    check(ctx.r3.u32 == 0x80004001 && read(64) == 0xA5A5A5A5, "unsupported Ex extension");
    check(wait() == X_STATUS_TIMEOUT, "unsupported extension event remains clear");
    ctx.r3.u32 = scratch + 320; ctx.r4.u32 = scratch + 256; ctx.r5.u32 = 0; ctx.lr = 0x823C7E68;
    __imp__sub_823C3870(ctx, base);
    check(ctx.r3.u32 == 1627 && read(256) == 0xA5A5A5A5 && ctx.r1.u32 == saved.r1.u32 &&
         ctx.r13.u32 == saved.r13.u32 && ctx.lr == 0x823C7E68, "original message IO wrapper");
    const auto* bytes = memory->TranslateVirtual(scratch);
    for (unsigned i = 0; i < snapshot.size(); ++i)
        if (!(i >= 32 && i < 36) && !(i >= 64 && i < 92) && bytes[i] != snapshot[i]) {
            REXLOG_ERROR("Content query guard changed: offset={} expected={:02X} actual={:02X}", i, snapshot[i], bytes[i]);
            ok = false;
        }
    ctx.r3.u32 = event; InvokeTitleImport("NtClose", ctx, base);
    ok = ctx.r3.u32 == X_STATUS_SUCCESS && ok;
    kthread->last_error = saved_error; ctx = saved;
    memory->SystemHeapFree(scratch);
    REXLOG_INFO("Bound content license zero-mask query / sync and OVERLAPPED events / XMsg IO errors / original 823C3870 / payload canaries: {} (worker {})",
                 ok ? "PASS" : "FAIL", index);
    return ok;
}
bool VerifyErrorImports(PPCContext& ctx, uint8_t* base, unsigned index) {
    struct Case { uint32_t status, error; };
    constexpr Case cases[] = {
        {0, 0}, {0xC0000263, 127}, {0xC000007A, 127}, {0xC0000135, 126},
        {0xC0000008, 6}, {0xC000000F, 2}, {0xC0000017, 8}, {0xC000000D, 87},
        {0xC0000022, 5}, {0x00000103, 997}, {0x80070005, 5}, {0xC0010042, 0x42},
        {0xD0000263, 127}, {0x20001234, 0x20001234}, {0xC0FE1234, 317},
    };
    bool ok = true;
    for (const auto& item : cases) {
        ctx.r3.u32 = item.status;
        InvokeTitleImport("RtlNtStatusToDosError", ctx, base);
        if (ctx.r3.u32 != item.error) {
            REXLOG_ERROR("NTSTATUS conversion mismatch: input={:08X} expected={} actual={}", item.status, item.error, ctx.r3.u32);
            ok = false;
        }
    }
    REXLOG_INFO("Bound RtlNtStatusToDosError / PPC ABI / exact error codes and fallback: {} (worker {}, {} cases)", ok ? "PASS" : "FAIL", index, std::size(cases));
    return ok;
}
bool VerifyModuleImports(PPCContext& ctx, uint8_t* base, unsigned index) {
    auto* runtime = rex::Runtime::instance();
    auto* memory = runtime->memory();
    auto* dispatcher = runtime->function_dispatcher();
    const uint32_t scratch = memory->SystemHeapAlloc(256);
    if (!scratch) Stop("module import scratch allocation");
    auto read = [&](uint32_t offset) { return uint32_t(*memory->TranslateVirtual<rex::be<uint32_t>*>(scratch + offset)); };
    auto put = [&](uint32_t offset, const char* text) { std::strcpy(memory->TranslateVirtual<char*>(scratch + offset), text); };
    put(0, index ? "XAM.XEX" : "xam.xex"); put(16, "xboxkrnl.exe");
    put(40, "XamGetExecutionId"); put(80, "__ufc3_missing_export__"); put(112, "__ufc3_missing_module__.xex");
    const NativeImportBinding* selected = nullptr;
    for (unsigned i = 0; i < kNativeImportCount; ++i)
        if (!std::strcmp(kNativeImports[i].name, "XamGetExecutionId")) selected = &kNativeImports[i];
    if (!selected) Stop("dynamic module export selection");
    const auto previous_lr = ctx.lr;
    ctx.lr = kTitle_entrypoint; // A real caller module selects the correct thunk pool.
    bool ok = true;
    uint32_t handles[2]{};
    for (unsigned i = 0; i < 2; ++i) {
        ctx.r3.u32 = scratch + i*16; ctx.r4.u32 = 9; ctx.r5.u32 = 0; ctx.r6.u32 = scratch + 160 + i*4;
        InvokeTitleImport("XexLoadImage", ctx, base);
        handles[i] = read(160 + i*4);
        auto module = runtime->kernel_state()->GetModule(i ? "xboxkrnl.exe" : "xam.xex");
        if (ctx.r3.u32 != X_STATUS_SUCCESS || !handles[i] || !module || handles[i] != module->hmodule_ptr())
            Stop("resident XexLoadImage handle");
    }
    ctx.r3.u32 = scratch; ctx.r4.u32 = scratch + 168; InvokeTitleImport("XexGetModuleHandle", ctx, base);
    ok = ctx.r3.u32 == X_ERROR_SUCCESS && read(168) == handles[0] && ok;
    ctx.r3.u32 = 0; ctx.r4.u32 = scratch + 168; InvokeTitleImport("XexGetModuleHandle", ctx, base);
    ok = ctx.r3.u32 == X_ERROR_SUCCESS && read(168) == runtime->kernel_state()->GetExecutableModule()->hmodule_ptr() && ok;
    ctx.r3.u32 = handles[0]; ctx.r4.u32 = scratch + 40; ctx.r5.u32 = scratch + 172;
    InvokeTitleImport("XexGetProcedureAddress", ctx, base);
    const uint32_t named = read(172);
    ok = ctx.r3.u32 == X_STATUS_SUCCESS && named && dispatcher->GetFunction(named) == selected->function && ok;
    ctx.r3.u32 = handles[0]; ctx.r4.u32 = selected->ordinal; ctx.r5.u32 = scratch + 176;
    InvokeTitleImport("XexGetProcedureAddress", ctx, base);
    ok = ctx.r3.u32 == X_STATUS_SUCCESS && read(176) == named && ok;
    if (named && dispatcher->GetFunction(named) == selected->function) {
        ctx.r3.u32 = scratch + 180;
        dispatcher->GetFunction(named)(ctx, base);
        const uint32_t execution_id = read(180);
        ok = ctx.r3.u32 == X_STATUS_SUCCESS && execution_id &&
             uint32_t(*memory->TranslateVirtual<rex::be<uint32_t>*>(execution_id + 12)) == 0x5451087D && ok;
    } else ok = false;
    ctx.r3.u32 = handles[0]; ctx.r4.u32 = 703; ctx.r5.u32 = scratch + 168;
    InvokeTitleImport("XexGetProcedureAddress", ctx, base);
    ok = ctx.r3.u32 == X_STATUS_DRIVER_ENTRYPOINT_NOT_FOUND && read(168) == 0 && ok;
    // The actual 0.15 startup request: optional Party export 0xAFF remains
    // unavailable, then the original error conversion must produce 127.
    ctx.r3.u32 = handles[0]; ctx.r4.u32 = 0xAFF; ctx.r5.u32 = scratch + 168;
    InvokeTitleImport("XexGetProcedureAddress", ctx, base);
    ok = ctx.r3.u32 == X_STATUS_DRIVER_ENTRYPOINT_NOT_FOUND && read(168) == 0 && ok;
    InvokeTitleImport("RtlNtStatusToDosError", ctx, base);
    ok = ctx.r3.u32 == 127 && ok;
    ctx.r3.u32 = handles[0]; ctx.r4.u32 = scratch + 80; ctx.r5.u32 = scratch + 168;
    InvokeTitleImport("XexGetProcedureAddress", ctx, base);
    ok = ctx.r3.u32 == X_STATUS_DRIVER_ENTRYPOINT_NOT_FOUND && read(168) == 0 && ok;
    ctx.r3.u32 = 0xFEE10000; ctx.r4.u32 = selected->ordinal; ctx.r5.u32 = scratch + 168;
    InvokeTitleImport("XexGetProcedureAddress", ctx, base);
    ok = ctx.r3.u32 == X_STATUS_INVALID_HANDLE && read(168) == 0 && ok;
    ctx.r3.u32 = scratch + 112; ctx.r4.u32 = 9; ctx.r5.u32 = 0; ctx.r6.u32 = scratch + 168;
    InvokeTitleImport("XexLoadImage", ctx, base);
    ok = ctx.r3.u32 == X_STATUS_NOT_IMPLEMENTED && read(168) == 0 && ok;
    ctx.r3.u32 = scratch; ctx.r4.u32 = 0x80000000; ctx.r5.u32 = 0; ctx.r6.u32 = scratch + 168;
    InvokeTitleImport("XexLoadImage", ctx, base);
    ok = ctx.r3.u32 == X_STATUS_NOT_IMPLEMENTED && read(168) == 0 && ok;
    for (uint32_t handle : handles) {
        ctx.r3.u32 = handle; InvokeTitleImport("XexUnloadImage", ctx, base);
        ok = ctx.r3.u32 == X_STATUS_SUCCESS && ok;
    }
    ctx.r3.u32 = 0xFEE10000; InvokeTitleImport("XexUnloadImage", ctx, base);
    ok = ctx.r3.u32 == X_STATUS_INVALID_HANDLE && ok;
    ctx.r3.u32 = scratch; ctx.r4.u32 = scratch + 168; InvokeTitleImport("XexGetModuleHandle", ctx, base);
    ok = ctx.r3.u32 == X_ERROR_SUCCESS && read(168) == handles[0] && ok; // Pinned after release.
    ctx.lr = previous_lr;
    memory->SystemHeapFree(scratch);
    REXLOG_INFO("Bound resident XexLoadImage / real HMODULE / name and ordinal lookup / dynamic thunk execution / unsupported requests / pinned unload: {} (worker {})", ok ? "PASS" : "FAIL", index);
    return ok;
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
    ok = ctx.r3.u32 == REXCVAR_GET(user_language) && ufc3::language::Valid(ctx.r3.u32) && ok;
    memory->SystemHeapFree(scratch);
    return ok;
}
void SpinInterruptProbe(PPCContext& ctx, uint8_t* base) {
    auto& state = *active_test;
    auto* memory = rex::Runtime::instance()->memory();
    auto* pcr = memory->TranslateVirtual<X_KPCR*>(ctx.r13.u32);
    auto* words = memory->TranslateVirtual<rex::be<uint32_t>*>(state.spin_lock);
    bool okay = ctx.r3.u32 == state.spin_lock && ctx.r13.u32 == state.worker_pcr[1] && !uint32_t(pcr->tls_ptr);
    state.spin_attempted->Set();
    ctx.r3.u32 = state.spin_lock; InvokeTitleImport("KfAcquireSpinLock", ctx, base);
    const uint32_t previous = ctx.r3.u32;
    okay = previous == 0 && pcr->current_irql == IRQL_DISPATCH &&
           uint32_t(words[0]) == ctx.r13.u32 && uint32_t(words[1]) == 0x13579BDF && okay;
    words[1] = 0x2468ACE0;
    ctx.r3.u32 = state.spin_lock; ctx.r4.u32 = previous;
    InvokeTitleImport("KfReleaseSpinLock", ctx, base);
    okay = !uint32_t(words[0]) && pcr->current_irql == 0 && okay;
    state.spin_interrupt_pass.store(okay, std::memory_order_release);
    state.spin_done->Set();
    ctx.r3.u32 = 0x51A10C4B;
}
bool VerifySpinLockImports(PPCContext& ctx, uint8_t* base, unsigned index) {
    auto& state = *active_test;
    auto* memory = rex::Runtime::instance()->memory();
    auto* pcr = memory->TranslateVirtual<X_KPCR*>(ctx.r13.u32);
    const PPCContext saved = ctx;
    const auto initial_irql = pcr->current_irql;
    const uint32_t scratch = memory->SystemHeapAlloc(32, 32);
    if (!scratch) return false;
    auto* local = memory->TranslateVirtual<rex::be<uint32_t>*>(scratch);
    std::memset(local, 0, 32); local[0] = 0xA55AA55A; local[3] = 0x5AA55AA5;
    const uint32_t lock = scratch + 4;
    bool okay = true;
    for (uint8_t level : {uint8_t(0), uint8_t(1), uint8_t(2)}) {
        pcr->current_irql = level;
        ctx.r3.u32 = lock; InvokeTitleImport("KfAcquireSpinLock", ctx, base);
        const uint32_t previous = ctx.r3.u32;
        okay = previous == level && pcr->current_irql == IRQL_DISPATCH &&
               uint32_t(local[1]) == saved.r13.u32 && okay;
        // A different inner lock must leave the outer DISPATCH level intact.
        ctx.r3.u32 = lock + 4; InvokeTitleImport("KfAcquireSpinLock", ctx, base);
        okay = ctx.r3.u32 == IRQL_DISPATCH && uint32_t(local[2]) == saved.r13.u32 && okay;
        ctx.r3.u32 = lock + 4; ctx.r4.u32 = IRQL_DISPATCH;
        InvokeTitleImport("KfReleaseSpinLock", ctx, base);
        okay = !uint32_t(local[2]) && pcr->current_irql == IRQL_DISPATCH && okay;
        ctx.r3.u32 = lock; ctx.r4.u32 = previous;
        InvokeTitleImport("KfReleaseSpinLock", ctx, base);
        okay = !uint32_t(local[1]) && pcr->current_irql == level && okay;
    }
    for (uint8_t level : {uint8_t(2), uint8_t(3), uint8_t(68)}) {
        pcr->current_irql = level;
        ctx.r3.u32 = lock; InvokeTitleImport("KeAcquireSpinLockAtRaisedIrql", ctx, base);
        okay = uint32_t(local[1]) == saved.r13.u32 && pcr->current_irql == level && okay;
        ctx.r3.u32 = lock; InvokeTitleImport("KeReleaseSpinLockFromRaisedIrql", ctx, base);
        okay = !uint32_t(local[1]) && pcr->current_irql == level && okay;
    }
    pcr->current_irql = 0;
    auto* shared = memory->TranslateVirtual<rex::be<uint32_t>*>(state.spin_lock);
    if (index == 0) {
        ctx.r3.u32 = state.spin_lock; InvokeTitleImport("KfAcquireSpinLock", ctx, base);
        const uint32_t previous = ctx.r3.u32;
        shared[1] = 0x13579BDF;
        state.spin_held->Set();
        Await(state.spin_attempted.get());
        auto* other_pcr = memory->TranslateVirtual<X_KPCR*>(state.worker_pcr[1]);
        const auto deadline = std::chrono::steady_clock::now() + 3s;
        while (__atomic_load_n(&other_pcr->current_irql, __ATOMIC_ACQUIRE) != IRQL_DISPATCH &&
               std::chrono::steady_clock::now() < deadline) rex::thread::MaybeYield();
        okay = other_pcr->current_irql == IRQL_DISPATCH && uint32_t(shared[0]) == saved.r13.u32 &&
               !state.spin_interrupt_pass.load() && okay;
        // The ISR is waiting on our spinlock. Kernel access by its owner must
        // remain possible, otherwise the old global IRQ lock deadlocks here.
        { auto global = rex::thread::global_critical_region::AcquireDirect();
          okay = uint32_t(shared[0]) == saved.r13.u32 && okay; }
        ctx.r3.u32 = state.spin_lock; ctx.r4.u32 = previous;
        InvokeTitleImport("KfReleaseSpinLock", ctx, base);
        Await(state.spin_done.get());
        okay = state.spin_interrupt_pass.load(std::memory_order_acquire) &&
               uint32_t(shared[1]) == 0x2468ACE0 && okay;
        shared[1] = 0;
    } else {
        Await(state.spin_held.get());
        auto* thread = XThread::GetCurrentThread();
        const uint32_t tls = pcr->tls_ptr;
        uint64_t args[] = {state.spin_lock};
        const auto result = rex::Runtime::instance()->function_dispatcher()->ExecuteInterrupt(
            thread->thread_state(), state.spin_callback, args, 1);
        okay = result == 0x51A10C4B && uint32_t(pcr->tls_ptr) == tls && pcr->current_irql == 0 &&
               state.spin_interrupt_pass.load(std::memory_order_acquire) && okay;
    }
    state.spin_ready[index]->Set(); Await(state.spin_ready[1 - index].get());
    for (unsigned round = 0; round < 200; ++round) {
        const bool raised = round & 1;
        if (raised) pcr->current_irql = IRQL_DISPATCH;
        ctx.r3.u32 = state.spin_lock;
        InvokeTitleImport(raised ? "KeAcquireSpinLockAtRaisedIrql" : "KfAcquireSpinLock", ctx, base);
        const uint32_t previous = raised ? 0 : ctx.r3.u32;
        okay = uint32_t(shared[0]) == saved.r13.u32 && pcr->current_irql == IRQL_DISPATCH && okay;
        const uint32_t value = shared[1]; rex::thread::MaybeYield(); shared[1] = value + 1;
        ctx.r3.u32 = state.spin_lock; ctx.r4.u32 = previous;
        InvokeTitleImport(raised ? "KeReleaseSpinLockFromRaisedIrql" : "KfReleaseSpinLock", ctx, base);
        okay = pcr->current_irql == (raised ? IRQL_DISPATCH : 0) && okay;
        pcr->current_irql = 0;
    }
    okay = uint32_t(local[0]) == 0xA55AA55A && uint32_t(local[3]) == 0x5AA55AA5 &&
           ctx.r1.u64 == saved.r1.u64 && ctx.r13.u64 == saved.r13.u64 && okay;
    memory->SystemHeapFree(scratch);
    pcr->current_irql = initial_irql; ctx = saved;
    REXLOG_INFO("Bound spinlock group / big-endian PCR owner / nested IRQL restore / raised levels / contended real interrupt / mutual exclusion: {} (worker {})", okay ? "PASS" : "FAIL", index);
    return okay;
}
#include "dpc_checks.inc"
#include "try_critical_checks.inc"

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
        REXLOG_INFO("Checking native exception resume and emergency observer on original XThread");
        rex::FlushLogging();
        if (!VerifyExceptionResume()) Stop("native exception resume on original XThread");
        REXLOG_INFO("Original XThread native exception resume / GPR SIMD FP state: PASS");
        // Execute the exact retail error path after the last lookup in 0.18,
        // including its PCR->KTHREAD last-error write (not just the API).
        REXLOG_INFO("Checking original 823C8DC0 error path / PCR / last-error write");
        rex::FlushLogging();
        const PPCContext saved_context = ctx;
        const uint32_t saved_dpc = pcr->prcb_data.dpc_active;
        auto* kthread = thread->guest_object<X_KTHREAD>();
        const uint32_t saved_error = kthread->last_error;
        pcr->prcb_data.dpc_active = 0;
        kthread->last_error = 0x12345678;
        ctx.r3.u32 = 0xC0000263;
        ctx.lr = 0x823C7E68;
        __imp__sub_823C8DC0(ctx, base);
        bool retail_error_ok = ctx.r3.u32 == 127 && uint32_t(kthread->last_error) == 127 &&
            ctx.r1.u32 == saved_context.r1.u32 && ctx.r13.u32 == thread->pcr_ptr() && ctx.lr == 0x823C7E68;
        pcr->prcb_data.dpc_active = 1;
        kthread->last_error = 0x12345678;
        ctx.r3.u32 = 0xC0000263;
        ctx.lr = 0x823C7E68;
        __imp__sub_823C8DC0(ctx, base);
        retail_error_ok = retail_error_ok && uint32_t(kthread->last_error) == 0x12345678 &&
            ctx.r1.u32 == saved_context.r1.u32 && ctx.lr == 0x823C7E68;
        pcr->prcb_data.dpc_active = saved_dpc;
        kthread->last_error = saved_error;
        ctx = saved_context;
        if (!retail_error_ok) Stop("original 823C8DC0 PCR/last-error path");
        REXLOG_INFO("Original 823C8DC0 / NTSTATUS conversion / KTHREAD last-error / DPC guard / stack and LR: PASS");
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
    ok = VerifyClockImports(ctx, base, index) && ok;
    ok = VerifyCalendarImports(ctx, base, index) && ok;
    ok = VerifyErrorImports(ctx, base, index) && ok;
    ok = VerifyMessageImport(ctx, base, index) && ok;
    ok = VerifyContentQueries(ctx, base, index) && ok;
    ok = VerifyStringInitializers(ctx, base, index) && ok;
    ok = VerifyTextConversions(ctx, base, index) && ok;
    ok = VerifyOptimizedVectorShuffles(index) && ok;
    ok = VerifyMainThreadServices(ctx, base, index) && ok;
    ok = VerifyThreadObjects(ctx, base, index) && ok;
    ok = VerifyThreadLookup(ctx, base, index) && ok;
    ok = VerifySpinLockImports(ctx, base, index) && ok;
    ok = VerifyDpcImports(ctx, base, index) && ok;
    ok = VerifyTryCriticalSection(ctx, base, index) && ok;
    ok = VerifyNativeVideoQueries(ctx, base) && ok;
    ok = VerifyNativeScaler(ctx, base) && ok;
    ok = VerifyControllerAndThreadName(ctx, base, index) && ok;
    ok = VerifyRtlMemory(ctx, base, index) && ok;
    ok = VerifyFontMethods(ctx, base, index) && ok;
    ok = VerifyMediaMethods(ctx, base, index) && ok;
    ok = VerifySceneCallbacks(ctx, base, index) && ok;
    ok = VerifyFightCallbacks(ctx, base, index) && ok;
    ok = VerifyVirtualCallbacks(ctx, base, index) && ok;
    ok = VerifyMutantImports(ctx, base, index) && ok;
    ok = VerifySuspendImports(ctx, base, index) && ok;
    ok = VerifyTimerImports(ctx, base, index) && ok;
    ok = VerifyDuplicateImports(ctx, base, index) && ok;
    ok = VerifyVoiceImports(ctx, base, index) && ok;
    ok = VerifyNetworkLogonImports(ctx, base, index) && ok;
    ok = VerifyMultiWait(ctx, base, index) && ok;
    ok = VerifyTitleNotificationsAndInlineEvents(ctx, base, index) && ok;
    ok = VerifyAudioStartupImports(ctx, base, index) && ok;
    if (index == 0) ok = VerifyNativeAudio(ctx, base) && ok;
    if (index == 0) ok = VerifyNotifications(ctx, base) && ok;
    if (index == 0) ok = VerifySystemVersion(ctx, base) && ok;
    if (index == 0) ok = VerifyNetworkStartup(ctx, base) && ok;
    if (index == 0) ok = VerifyLocalProfileServices(ctx, base) && ok;
    ok = VerifyModuleImports(ctx, base, index) && ok;
    ok = VerifyBoundServices(ctx, base, index) && ok;
    ok = VerifyContentStorage(ctx, base, index) && ok;
    ok = VerifyLocalGameContext(ctx, base, index) && ok;
    ok = VerifySha256Imports(ctx, base, index) && ok;
    ok = VerifyAchievementImports(ctx, base, index) && ok;
    ok = VerifyFileImports(ctx, base, index) && ok;
    if(index==0&&!VerifyPortugueseAssets())Stop("Portuguese DAT/ytx/PT assets missing or modified");
    // Both file tests must finish before page-accounting comparisons. Their
    // physical IO buffers must not race this test's release/reuse assertions.
    state.physical_ready[index]->Set();
    AwaitFileChecks(state.physical_ready[1 - index].get(), index);
    {
        std::lock_guard<std::mutex> lock(state.physical_checks_mutex);
        ok = VerifyPhysicalImports(ctx, base, index) && ok;
    }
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
    if (!dispatcher->HasAnyFunctionTable() && !dispatcher->InitializeFunctionTable(0x82220000, 0x0103CDB0, image.base, image.size, true)) return false;
    const uint32_t start = dispatcher->AllocateThunk(&TestWorker, 0);
    if (!start) return false;
    if (!BindTitleImports(runtime, *kernel->GetExecutableModule()) || !PrepareFileImportChecks(runtime)) return false;
    timer_completion_thunk=runtime.function_dispatcher()->AllocateThunk(&TimerCompletionProbe,0);
    if(!timer_completion_thunk)return false;
    scene_comparator_probe=dispatcher->AllocateThunk(&SceneComparatorProbe,0);
    if(!scene_comparator_probe)return false;
    TestState state;
    state.mutant_held=rex::thread::Event::CreateManualResetEvent(false);
    state.mutant_attempted=rex::thread::Event::CreateManualResetEvent(false);
    state.mutant_partial=rex::thread::Event::CreateManualResetEvent(false);
    state.mutant_still_held=rex::thread::Event::CreateManualResetEvent(false);
    state.mutant_released=rex::thread::Event::CreateManualResetEvent(false);
    state.mutant_done=rex::thread::Event::CreateManualResetEvent(false);
    state.image_base = image.base;
    state.suspend_callback = dispatcher->AllocateThunk(&SuspendProbeThread, 0);
    if (!state.suspend_callback) return false;
    for (auto& probe:state.suspend_probes) {
        probe.entered=rex::thread::Event::CreateManualResetEvent(false);
        if (!probe.entered) return false;
    }
    state.media_probe = dispatcher->AllocateThunk(&MediaProbe, 0);
    if (!state.media_probe) return false;
    state.delay_apc = dispatcher->AllocateThunk(&DelayApc, 0);
    state.audio_callback = dispatcher->AllocateThunk(&AudioRenderProbe, 0);
    state.spin_callback = dispatcher->AllocateThunk(&SpinInterruptProbe, 0);
    state.dpc_callback = dispatcher->AllocateThunk(&DpcProbeRoutine, 0);
    state.dpc_interrupt_callback = dispatcher->AllocateThunk(&DpcInterruptProbe, 0);
    if (!state.dpc_callback || !state.dpc_interrupt_callback) return false;
    if (!state.delay_apc || !state.audio_callback || !state.spin_callback) return false;
    state.spin_held = rex::thread::Event::CreateManualResetEvent(false);
    state.spin_attempted = rex::thread::Event::CreateManualResetEvent(false);
    state.spin_done = rex::thread::Event::CreateManualResetEvent(false);
    if (!state.spin_held || !state.spin_attempted || !state.spin_done) return false;
    state.try_held = rex::thread::Event::CreateManualResetEvent(false);
    state.try_failed = rex::thread::Event::CreateManualResetEvent(false);
    state.try_released = rex::thread::Event::CreateManualResetEvent(false);
    state.try_acquired = rex::thread::Event::CreateManualResetEvent(false);
    if (!state.try_held || !state.try_failed || !state.try_released || !state.try_acquired) return false;
    state.allocated = rex::thread::Event::CreateManualResetEvent(false);
    for (unsigned i = 0; i < 2; ++i) {
        state.written[i] = rex::thread::Event::CreateManualResetEvent(false);
        state.read[i] = rex::thread::Event::CreateManualResetEvent(false);
        state.physical_ready[i] = rex::thread::Event::CreateManualResetEvent(false);
        state.spin_ready[i] = rex::thread::Event::CreateManualResetEvent(false);
        state.try_ready[i] = rex::thread::Event::CreateManualResetEvent(false);
        if (!state.try_ready[i]) return false;
        if (!state.written[i] || !state.read[i] || !state.physical_ready[i] || !state.spin_ready[i]) return false;
    }
    if (!state.allocated) return false;
    const uint32_t outputs = memory->SystemHeapAlloc(128);
    if (!outputs) return false;
    state.spin_lock = outputs + 96;
    std::memset(memory->TranslateVirtual(state.spin_lock), 0, 16);
    *memory->TranslateVirtual<rex::be<uint32_t>*>(outputs + 104) = 0xA55AA55A;
    *memory->TranslateVirtual<rex::be<uint32_t>*>(outputs + 108) = 0x5AA55AA5;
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
    const uint16_t initial_xam_refs = memory->TranslateVirtual<X_LDR_DATA_TABLE_ENTRY*>(kernel->GetModule("xam.xex")->hmodule_ptr())->load_count;
    const uint16_t initial_xbox_refs = memory->TranslateVirtual<X_LDR_DATA_TABLE_ENTRY*>(kernel->GetModule("xboxkrnl.exe")->hmodule_ptr())->load_count;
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
        state.worker_pcr[i] = workers[i]->pcr_ptr();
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
    bool ok = !uint32_t(*memory->TranslateVirtual<rex::be<uint32_t>*>(state.spin_lock)) &&
              uint32_t(*memory->TranslateVirtual<rex::be<uint32_t>*>(state.spin_lock + 4)) == 400 &&
              uint32_t(*memory->TranslateVirtual<rex::be<uint32_t>*>(outputs + 104)) == 0xA55AA55A &&
              uint32_t(*memory->TranslateVirtual<rex::be<uint32_t>*>(outputs + 108)) == 0x5AA55AA5 &&
              state.entered.load() == 2 && state.unwound.load() == 2 &&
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
    const bool refs_ok = uint16_t(memory->TranslateVirtual<X_LDR_DATA_TABLE_ENTRY*>(kernel->GetModule("xam.xex")->hmodule_ptr())->load_count) == initial_xam_refs &&
                         uint16_t(memory->TranslateVirtual<X_LDR_DATA_TABLE_ENTRY*>(kernel->GetModule("xboxkrnl.exe")->hmodule_ptr())->load_count) == initial_xbox_refs;
    ok = refs_ok && ok;
    REXLOG_INFO("Resident kernel module references balanced after both guest workers: {}", refs_ok ? "PASS" : "FAIL");
    memory->SystemHeapFree(outputs);
    active_test = nullptr;
    REXLOG_INFO("Bound title calls / XThread / PCR / TLS / UFC3 functions: {}", ok ? "PASS" : "FAIL");
    REXLOG_INFO("Implicit and ExTerminateThread exits / C++ unwind / process list and handle cleanup: {}", ok ? "PASS" : "FAIL");
    return ok;
}
#include "scaler_preflight.inc"
bool VerifyNativeVideoQueries(PPCContext& ctx, uint8_t* base) {
    auto* memory = rex::Runtime::instance()->memory();
    const PPCContext saved = ctx;
    const uint32_t scratch = memory->SystemHeapAlloc(256, 32);
    if (!scratch) return false;
    auto* words = memory->TranslateVirtual<rex::be<uint32_t>*>(scratch);
    for (unsigned i = 0; i < 64; ++i) words[i] = 0xA55AA55A;
    bool okay = true;
    ctx.r3.u32 = scratch + 16;
    InvokeTitleImport("VdQueryVideoMode", ctx, base);
    const bool low=ufc3::gpu::video::Startup540();
    const auto expected=ufc3::video_check::Expected(low);
    okay = ufc3::video_check::MatchesMode(words+4,low) && okay;
    REXLOG_INFO("Video preflight selected guest canvas={}x{}; native output=1280x720",expected[0],expected[1]);
    okay = uint32_t(words[3]) == 0xA55AA55A && uint32_t(words[16]) == 0xA55AA55A && okay;
    InvokeTitleImport("VdQueryVideoFlags", ctx, base);
    okay = ctx.r3.u32 == 3 && okay;
    ctx.r3.u32 = scratch + 80; ctx.r4.u32 = scratch + 84;
    InvokeTitleImport("VdGetCurrentDisplayGamma", ctx, base);
    const float gamma = float(*memory->TranslateVirtual<rex::be<float>*>(scratch + 84));
    okay = uint32_t(words[20]) == 2 && gamma > 2.22f && gamma < 2.23f &&
           uint32_t(words[19]) == 0xA55AA55A && uint32_t(words[22]) == 0xA55AA55A && okay;
    ctx.r3.u32 = scratch + 112;
    InvokeTitleImport("VdGetCurrentDisplayInformation", ctx, base);
    okay = ufc3::video_check::MatchesDisplay(uint32_t(words[28]),uint32_t(words[46]),low) &&
           uint32_t(words[27]) == 0xA55AA55A && uint32_t(words[50]) == 0xA55AA55A && okay;
    // During this worker preflight the console still owns the display: the
    // engine must reject initialization, rather than advertise a missing GPU.
    ctx.r3.u32 = 0; ctx.r4.u32 = 0; ctx.r5.u32 = 0; ctx.r6.u32 = 0; ctx.r7.u32 = 0;
    InvokeTitleImport("VdInitializeEngines", ctx, base);
    okay = ctx.r3.u32 == 0 && ctx.r1.u64 == saved.r1.u64 && ctx.r13.u64 == saved.r13.u64 && okay;
    ctx.r3.u32 = 0;
    InvokeTitleImport("VdSetSystemCommandBufferGpuIdentifierAddress", ctx, base);
    // Ordinal 479 is called with this ME_INIT buffer by the unchanged title.
    std::array<uint8_t, 256> packet_snapshot{};
    for (size_t i = 0; i < ufc3::gpu::detail::kMeInitPacket.size(); ++i)
        words[4 + i] = ufc3::gpu::detail::kMeInitPacket[i];
    std::memcpy(packet_snapshot.data(), words, packet_snapshot.size());
    const auto verify_packet = [&](uint32_t address, uint32_t count) {
        ctx.r3.u32 = address; ctx.r4.u32 = count;
        InvokeTitleImport("KiApcNormalRoutineNop", ctx, base);
        return ctx.r3.u32;
    };
    okay = verify_packet(scratch + 16, 19) == 0 &&
           std::memcmp(packet_snapshot.data(), words, packet_snapshot.size()) == 0 && okay;
    for (uint32_t count : {0u, 18u, 20u, 0xFFFFFFFFu})
        okay = verify_packet(scratch + 16, count) != 0 && okay;
    for (uint32_t address : {0u, scratch + 17, 0xFEE10000u, 0xFFFFFFFCu})
        okay = verify_packet(address, 19) != 0 && okay;
    for (size_t i = 0; i < ufc3::gpu::detail::kMeInitPacket.size(); ++i) {
        const uint32_t original = words[4 + i];
        words[4 + i] = original ^ 1;
        okay = verify_packet(scratch + 16, 19) != 0 && uint32_t(words[4 + i]) == (original ^ 1) && okay;
        words[4 + i] = original;
    }
    okay = std::memcmp(packet_snapshot.data(), words, packet_snapshot.size()) == 0 && okay;
    REXLOG_INFO("Bound ordinal 479 / title ME_INIT verification / original 19-word packet / all-word mutation rejection / invalid ranges / memory preservation: {}", okay ? "PASS" : "FAIL");
    ctx.r3.u32 = scratch + 224;
    InvokeTitleImport("VdSetSystemCommandBufferGpuIdentifierAddress", ctx, base);
    okay = uint32_t(words[55]) == 0xA55AA55A && uint32_t(words[56]) == 0xA55AA55A &&
           uint32_t(words[57]) == 0xA55AA55A && okay;
    ctx.r3.u32 = 0;
    InvokeTitleImport("VdSetSystemCommandBufferGpuIdentifierAddress", ctx, base);
    memory->SystemHeapFree(scratch);
    okay = ctx.r1.u64 == saved.r1.u64 && ctx.r13.u64 == saved.r13.u64 && okay;
    ctx = saved;
    REXLOG_INFO("Native video queries / PPC ABI / selected video fields / gamma / output canaries / unavailable engine rejected / null identifier detach / registration preserves memory: {}", okay ? "PASS" : "FAIL");
    return okay;
}
bool VerifyStackReuse(rex::Runtime& runtime) {
    // Exercise the original heap release/reallocation path that failed before
    // PrepareModuleLaunch in 0.11, keeping actual None/RW/None guards in place.
    auto* memory = runtime.memory();
    auto* heap = memory->LookupHeap(0x70000000);
    const uint32_t page = heap->page_size();
    const uint32_t size = kTitle_default_stack + 2 * page;
    uint32_t first = 0;
    auto access_is = [&](uint32_t address, rex::memory::PageAccess expected) {
        size_t length = 0;
        rex::memory::PageAccess actual;
        return rex::memory::QueryProtect(memory->TranslateVirtual(address), length, actual) &&
               length >= page && actual == expected;
    };
    for (unsigned cycle = 0; cycle < 3; ++cycle) {
        uint32_t address = 0;
        if (!heap->AllocRange(0x70000000, 0x7F000000, size, page,
                rex::memory::kMemoryAllocationReserve | rex::memory::kMemoryAllocationCommit,
                rex::memory::kMemoryProtectRead | rex::memory::kMemoryProtectWrite, false, &address)) return false;
        if (!first) first = address;
        bool ok = address == first && access_is(address, rex::memory::PageAccess::kReadWrite) &&
                  access_is(address + size - page, rex::memory::PageAccess::kReadWrite);
        // Real reads/writes after reallocation also verify the body and both
        // former guard pages became accessible again.
        if (ok) {
            for (uint32_t offset : {0u, page, size - page}) {
                auto* word = memory->TranslateVirtual<volatile uint32_t*>(address + offset);
                *word = 0x12345670 + cycle;
                ok = *word == 0x12345670 + cycle && ok;
            }
        }
        ok = heap->Protect(address, page, rex::memory::kMemoryProtectNoAccess) && ok;
        ok = heap->Protect(address + size - page, page, rex::memory::kMemoryProtectNoAccess) && ok;
        ok = access_is(address, rex::memory::PageAccess::kNoAccess) &&
             access_is(address + page, rex::memory::PageAccess::kReadWrite) &&
             access_is(address + size - page, rex::memory::PageAccess::kNoAccess) && ok;
        ok = heap->Release(address) && ok;
        if (!ok) return false;
    }
    REXLOG_INFO("Original stack heap release / guarded None-RW-None reuse: PASS (3 cycles, base={:08X}, size={:08X})", first, size);
    return true;
}
bool VerifyStartupCallbackCoverage(rex::Runtime& runtime) {
    auto* memory = runtime.memory();
    auto* dispatcher = runtime.function_dispatcher();
    constexpr uint32_t ranges[][2] = {{0x83264600, 0x8326460C},
                                    {0x83264610, 0x8326BB48},
                                    {0x8326BB4C, 0x8326BB5C}};
    unsigned active = 0;
    for (const auto& range : ranges) {
        for (uint32_t address = range[0]; address < range[1]; address += 4) {
            const uint32_t target = *memory->TranslateVirtual<rex::be<uint32_t>*>(address);
            if (!target || target == 0xFFFFFFFF) continue;
            if ((target & 3) || target < 0x82220000 || target >= 0x8325CDB0 || !dispatcher->GetFunction(target)) {
                REXLOG_ERROR("Unregistered original CRT callback: slot={:08X} target={:08X}", address, target);
                return false;
            }
            ++active;
        }
    }
    const bool ok = active == 7503 && dispatcher->GetFunction(0x831820A8) == &__imp__sub_831820A8;
    REXLOG_INFO("Original CRT callback table coverage: {} ({} active slots, supplemental target 831820A8)", ok ? "PASS" : "FAIL", active);
    return ok;
}

bool RegisterAudioCallbacks(rex::runtime::FunctionDispatcher& dispatcher) {
    for (const auto& callback : ufc3::nx::kRecoveredAudioCallbacks) {
        if (dispatcher.GetFunction(callback.target) || !dispatcher.SetFunction(callback.target, callback.body)) {
            REXLOG_ERROR("Original audio function registration failed: target={:08X}", callback.target);
            return false;
        }
    }
    return true;
}

bool VerifyAudioCallbackCoverage(rex::Runtime& runtime) {
    auto* memory = runtime.memory();
    auto* dispatcher = runtime.function_dispatcher();
    auto* base = memory->virtual_membase();
    for (const auto& entry : ufc3::nx::kAudioVtable) {
        const uint32_t target = *memory->TranslateVirtual<rex::be<uint32_t>*>(entry.slot);
        auto* body = dispatcher->GetFunction(target);
        if (target != entry.target || !body || REX_LOOKUP_FUNC(base, target) != body) {
            REXLOG_ERROR("Original audio vtable mismatch: slot={:08X} target={:08X} expected={:08X}",
                         entry.slot, target, entry.target);
            return false;
        }
    }
    for (const auto& callback : ufc3::nx::kRecoveredAudioCallbacks) {
        if (dispatcher->GetFunction(callback.target) != callback.body) {
            REXLOG_ERROR("Original audio body mismatch: target={:08X}", callback.target);
            return false;
        }
    }
    REXLOG_INFO("Original audio vtable coverage: PASS ({} slots, {} recovered targets)",
                std::size(ufc3::nx::kAudioVtable), std::size(ufc3::nx::kRecoveredAudioCallbacks));
    return true;
}
}
int main(int argc, char** argv) {
    consoleInit(nullptr);
    mkdir("sdmc:/switch", 0777); mkdir("sdmc:/switch/ufc3", 0777);
    rex::LogConfig logging;
    // The libnx software renderer lazily dequeues buffers from drawChar. SDK
    // workers must not write to it while main flushes/swaps that same buffer.
    logging.log_to_console = false; logging.log_file = "sdmc:/switch/ufc3/runtime.log";
    logging.flush_level=spdlog::level::warn;
    REXCVAR_SET(log_flush_interval,2);
    rex::InitLogging(logging); rex::cvar::Init(argc, argv);
    REXCVAR_SET(user_language,ufc3::language::Load());
    REXLOG_INFO("[language-choice] active={} from language.cfg; 1=English 9=Portuguese; next launch applies selection",REXCVAR_GET(user_language));
    REXLOG_INFO("[logging] info buffered; warnings/errors flushed immediately; background flush every 2s");
    u64 permitted_cores=0,assigned_cores=0;s32 assigned_core=-1;
    Result core_query=svcGetInfo(&permitted_cores,InfoType_CoreMask,CUR_PROCESS_HANDLE,0);
    Result core_assign=R_SUCCEEDED(core_query)&&permitted_cores?svcSetThreadCoreMask(envGetMainThreadHandle(),-1,permitted_cores):core_query;
    Result core_verify=svcGetThreadCoreMask(&assigned_core,&assigned_cores,envGetMainThreadHandle());
    REXLOG_INFO("[cpu-cores] process-mask={:X} main-mask={:X} query={:08X} assign={:08X} verify={:08X}; SDK workers inherit permitted process mask",permitted_cores,assigned_cores,core_query,core_assign,core_verify);
    u64 aslr_base=0,aslr_size=0;
    const Result aslr_base_rc=svcGetInfo(&aslr_base,InfoType_AslrRegionAddress,CUR_PROCESS_HANDLE,0);
    const Result aslr_size_rc=svcGetInfo(&aslr_size,InfoType_AslrRegionSize,CUR_PROCESS_HANDLE,0);
    unsigned aslr_bits=0;for(u64 remaining=aslr_size?aslr_size-1:0;remaining;remaining>>=1)++aslr_bits;
    REXLOG_INFO("[address-space] ASLR-base={:016X} size={:016X} span-bits={} base-query={:08X} size-query={:08X}",aslr_base,aslr_size,aslr_bits,aslr_base_rc,aslr_size_rc);
    REXLOG_INFO("[video-default] initial1280x720; saved resolution restored before renderer initialization;540p requires restart");
    bool ready = false;
    bool diagnostic_console_active = true;
    REXLOG_INFO("UFC3 native runtime 0.136.0; native deko3d graphics / PM4 ring / translated shader library; original game entrypoint after preflight");
    rex::FlushLogging();
    try {
        if (!InitializeNativeFaultReport()) throw std::runtime_error("Emergency fault report file verification failed");
        REXLOG_INFO("Native emergency report / preopened SD file / synthetic context roundtrip / reset before launch: PASS");
        StartupWatchdog watchdog;
        std::printf("UFC3 - Startup 0.136\nInicializando...\nDetalhes: /switch/ufc3/runtime.log\n");
        consoleUpdate(nullptr);
        if (!VerifyExceptionResume()) throw std::runtime_error("Native recoverable fault/register resume failed");
        REXLOG_INFO("Native recoverable write fault / GPR SIMD FP register resume: PASS");
        if (!ufc3::gpu::VerifyStandalonePresenter()) throw std::runtime_error("Standalone presenter lifecycle regression failed");
        rex::FlushLogging();
        rex::Runtime runtime("sdmc:/switch/ufc3/game", "sdmc:/switch/ufc3/user");
        rex::RuntimeConfig config; config.tool_mode = false;
        config.graphics = ufc3::gpu::CreateGraphicsSystem();
        config.kernel_init = [](rex::Runtime* runtime, KernelState*) { InitializeKernelModules(*runtime); };
        config.audio_factory = CreateSwitchAudioSystem;
        const auto status = runtime.Setup(PPCImageConfig, std::move(config));
        if (status != X_STATUS_SUCCESS) throw std::runtime_error("Runtime::Setup failed");
        if (!runtime.audio_system()) throw std::runtime_error("Native audio system setup failed");
        if (!VerifyXmaMmio(runtime)) throw std::runtime_error("XMA MMIO dispatch verification failed");
        auto* dispatcher = runtime.function_dispatcher();
        if (dispatcher->GetFunction(0x831820A8) || !dispatcher->SetFunction(0x831820A8, &__imp__sub_831820A8))
            throw std::runtime_error("Supplemental original callback registration failed");
        if (!RegisterAudioCallbacks(*dispatcher)) throw std::runtime_error("Original audio registration failed");
        if (!RegisterFontCallbacks(*dispatcher)) throw std::runtime_error("Original font registration failed");
        if (!RegisterMediaCallbacks(*dispatcher)) throw std::runtime_error("Original audio-interface registration failed");
        if (!RegisterSceneCallbacks(*dispatcher)) throw std::runtime_error("Original scene/resource registration failed");
        if (!RegisterFightCallbacks(*dispatcher)) throw std::runtime_error("Original fight callback registration failed");
        if (!RegisterVirtualCallbacks(*dispatcher)) throw std::runtime_error("Original audited callback registration failed");
        REXLOG_INFO("Original Runtime / KernelState initialization: PASS");
        {
            object_ref<UserModule> module(new UserModule(runtime.kernel_state()));
            const auto loaded = module->LoadFromFile("game:\\default.xex");
            if (loaded != X_STATUS_SUCCESS) throw std::runtime_error("Original UserModule::LoadFromFile failed");
            if (!VerifyModule(runtime, *module)) throw std::runtime_error("Title module metadata/image mismatch");
            if (!VerifyStartupCallbackCoverage(runtime)) throw std::runtime_error("Original CRT callback coverage failed");
            if (!VerifyAudioCallbackCoverage(runtime)) throw std::runtime_error("Original audio callback coverage failed");
            if (!runtime.kernel_state()->RegisterUserModule(module)) throw std::runtime_error("Title module registration failed");
            runtime.kernel_state()->SetExecutableModule(module);
            if (!VerifyKernelModuleGlobals(runtime, *module)) throw std::runtime_error("Kernel variable initialization failed");
            auto* process = runtime.memory()->TranslateVirtual<X_KPROCESS*>(runtime.kernel_state()->GetTitleProcess());
            if (uint32_t(process->tls_static_data_address) != kTitle_tls_raw_address ||
                uint32_t(process->tls_data_size) != kTitle_tls_data_size ||
                uint32_t(process->kernel_stack_size) != kTitle_default_stack)
                throw std::runtime_error("Title process TLS/stack configuration mismatch");
            REXLOG_INFO("Original executable module / title process TLS and stack configuration: PASS");
            REXLOG_INFO("Starting title import and Xbox kernel preflight; original xstart follows after checks");
            rex::FlushLogging();
            const ufc3::nx::LoadedImage image{module->xex_module()->base_address(), module->xex_module()->image_size(), module->entry_point()};
            InitializeTitleInput();
            watchdog.SetStage(StartupWatchdog::Preflight);
            ready = VerifyThreads(runtime, image);
            if (!ready) throw std::runtime_error("Startup preflight failed");
            if (!VerifyStackReuse(runtime)) throw std::runtime_error("Guarded stack reuse failed");
            REXLOG_INFO("UFC3 startup preflight: PASS; 1 supplemental CRT callback and {} original audio functions registered",
                        std::size(ufc3::nx::kRecoveredAudioCallbacks));
            auto game_thread = runtime.PrepareModuleLaunch();
            if (!game_thread) throw std::runtime_error("Original main XThread preparation failed");
            std::printf("\nVerificacoes concluidas.\nIniciando codigo original...\n+ = Start do jogo; HOME para sair.\n");
            consoleUpdate(nullptr);
            REXLOG_INFO("Diagnostic status display submitted before title resume; runtime messages use file only");
            REXLOG_INFO("Releasing diagnostic console; creating native GPU device and display; original title is still suspended");
            rex::FlushLogging();
            consoleExit(nullptr);
            diagnostic_console_active = false;
            watchdog.RestoreMainPriority();
            watchdog.SetStage(StartupWatchdog::Graphics);
            ufc3::gpu::video::Configure();
            REXLOG_INFO("[graphics-settings] restored={}; menu changes saved on close",ufc3::gpu::overlay::LoadSettings());
            REXLOG_INFO("[frame-cap] maximum=60; AUTO follows original engine target25/30/50/60; invalid target or manual mode=60; sleep remaining budget; original simulation unchanged");
            REXLOG_INFO("[render-resolution] selected={}x{} physical-output=1280x720; explicit render_resolution.cfg; legacy flags ignored",ufc3::gpu::video::Width(),ufc3::gpu::video::Height());
            if (!ufc3::gpu::ActivateGraphics(runtime.graphics_system())) {
                REXLOG_ERROR("Native graphics activation/preflight failed; original title was not resumed");
                rex::FlushLogging(); svcExitProcess();
            }
            ufc3::gpu::PaintGraphics(runtime.graphics_system());
            REXLOG_INFO("Native GPU device / presentation shaders / attached display: PASS; game-frame output remains unverified");
            if (!ArmNativeFaultReportForTitle()) {
                REXLOG_ERROR("Emergency report reset before title launch failed");
                rex::FlushLogging(); svcExitProcess();
            }
            REXLOG_INFO("UFC3 startup: entering original xstart at {:08X}; native graphics active; unsupported calls stop the process", image.entry);
            rex::FlushLogging();
            watchdog.Arm(180,StartupWatchdog::Launch);
            if (game_thread->Resume() != X_STATUS_SUCCESS) throw std::runtime_error("Main XThread resume failed");
            REXLOG_INFO("Title controls: Plus=Start, Minus=Back; UI heartbeat watchdog active, no total playtime limit");
            for (;;) {
                // Bound an unresponsive native UI, not the length of a healthy
                // game session. Controller buttons belong to the title.
                watchdog.Arm(180,StartupWatchdog::Applet);
                if (!appletMainLoop()) {
                    REXLOG_WARN("UFC3 startup stopped: appletMainLoop requested exit");
                    break;
                }
                Ufc3ReportAudioHealth();
                watchdog.SetStage(StartupWatchdog::Paint);
                ufc3::gpu::PaintGraphics(runtime.graphics_system());
                watchdog.SetStage(StartupWatchdog::MainWait);
                uint64_t nowait = 0;
                if (game_thread->Wait(0, 0, 0, &nowait) == X_STATUS_SUCCESS) {
                    REXLOG_INFO("UFC3 original main thread returned; exit status {:08X}",
                                uint32_t(game_thread->guest_object<X_KTHREAD>()->exit_status));
                    break;
                }
                watchdog.SetStage(StartupWatchdog::Input);
                watchdog.SetStage(StartupWatchdog::Sleep);
                // PaintGraphics waits for a published frame (bounded 20ms for
                // applet/input service). Do not add another polling delay.
            }
            rex::FlushLogging();
            // Guest-created workers may still be active. Let Horizon reclaim
            // the process instead of unloading code/TLS beneath those workers.
            svcExitProcess();
        }
        runtime.Shutdown();
        ready = !rex::Runtime::instance() && !KernelState::shared() && ready;
        REXLOG_INFO("Original Runtime / KernelState / memory teardown: {}", ready ? "PASS" : "FAIL");
    } catch (const std::exception& error) {
        REXLOG_ERROR("Startup initialization exception: {}", error.what()); ready = false;
        if (!diagnostic_console_active) { rex::FlushLogging(); svcExitProcess(); }
    }
    rex::thread::ShutdownSwitchTimerQueue();
    if (!ufc3::nx::ShutdownNativeThreads()) Stop("native teardown");
    REXLOG_INFO("Startup preflight stage complete: {}", ready ? "PASS" : "FAIL"); rex::FlushLogging();
    std::printf("\nUFC3 startup: %s\nAinda sem menu ou luta.\nRegistro: /switch/ufc3/runtime.log\n+: encerrar\n", ready ? "pronto" : "falha");
    padConfigureInput(1, HidNpadStyleSet_NpadStandard);
    PadState pad; padInitializeDefault(&pad);
    consoleUpdate(nullptr);
    while (appletMainLoop()) { padUpdate(&pad); if (padGetButtonsDown(&pad) & HidNpadButton_Plus) break; rex::thread::Sleep(10ms); }
    rex::ShutdownLogging(); consoleExit(nullptr); return ready ? 0 : 1;
}
