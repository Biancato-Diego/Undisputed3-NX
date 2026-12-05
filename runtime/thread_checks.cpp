#include <switch.h>
#include <rex/thread.h>
#include <rex/logging.h>
#include <rex/system/xmemory.h>
#include <rex/system/thread_state.h>
#include <rex/system/function_dispatcher.h>
#include <rex/system/export_resolver.h>
#include "xex_image_switch.h"
#include <array>
#include <atomic>

extern "C" void __imp__sub_82B4E130(PPCContext&, uint8_t*);
extern "C" void __imp__sub_82B4CB68(PPCContext&, uint8_t*);
namespace ufc3::nx {
using namespace std::chrono_literals;
namespace {
[[noreturn]] void WorkerFailure(const char* stage) {
    REXLOG_ERROR("Native worker stage failed: {}; exiting before guest memory can be released", stage);
    rex::FlushLogging();
    svcExitProcess();
}
void Join(rex::thread::Thread* thread) {
    try {
        if (rex::thread::Wait(thread, false, 5s) != rex::thread::WaitResult::kSuccess) WorkerFailure("join timeout");
    } catch (...) { WorkerFailure("join exception"); }
}
}
bool VerifyNativeSynchronization() {
    using namespace rex::thread;
    using Event = rex::thread::Event;
    using Semaphore = rex::thread::Semaphore;
    using Thread = rex::thread::Thread;
    auto manual = Event::CreateManualResetEvent(false);
    auto automatic = Event::CreateAutoResetEvent(false);
    auto semaphore = Semaphore::Create(1, 2);
    auto mutant = Mutant::Create(false);
    if (!manual || !automatic || !semaphore || !mutant) return false;
    if (Wait(manual.get(), false, 0ms) != WaitResult::kTimeout) return false;
    manual->Set();
    if (Wait(manual.get(), false, 0ms) != WaitResult::kSuccess || Wait(manual.get(), false, 0ms) != WaitResult::kSuccess) return false;
    manual->Reset();
    automatic->Set();
    if (Wait(automatic.get(), false, 0ms) != WaitResult::kSuccess || Wait(automatic.get(), false, 0ms) != WaitResult::kTimeout) return false;
    WaitHandle* all[] = {semaphore.get(), manual.get()};
    if (WaitAll(all, 2, false, 0ms) != WaitResult::kTimeout || Wait(semaphore.get(), false, 0ms) != WaitResult::kSuccess) return false;
    int previous = -1;
    if (semaphore->Release(3, nullptr) || !semaphore->Release(2, &previous) || previous != 0) return false;
    if (Wait(semaphore.get(), false, 0ms) != WaitResult::kSuccess || Wait(semaphore.get(), false, 0ms) != WaitResult::kSuccess || Wait(semaphore.get(), false, 0ms) != WaitResult::kTimeout) return false;
    WaitHandle* either[] = {manual.get(), automatic.get()};
    automatic->Set();
    if (WaitAny(either, 2, false, 0ms) != std::pair{WaitResult::kSuccess, size_t(1)}) return false;
    automatic->Set();
    if (SignalAndWait(manual.get(), automatic.get(), false, 0ms) != WaitResult::kSuccess || Wait(manual.get(), false, 0ms) != WaitResult::kSuccess) return false;
    manual->Reset();
    manual->Pulse();
    if (Wait(manual.get(), false, 0ms) != WaitResult::kTimeout) return false;
    if (Wait(mutant.get(), false, 0ms) != WaitResult::kSuccess || Wait(mutant.get(), false, 0ms) != WaitResult::kSuccess || !mutant->Release() || !mutant->Release() || mutant->Release()) return false;
    int callback_order = 0;
    Thread::GetCurrentThread()->QueueUserCallback([&] { if (callback_order == 0) callback_order = 1; });
    Thread::GetCurrentThread()->QueueUserCallback([&] { if (callback_order == 1) callback_order = 2; });
    if (Wait(manual.get(), true, 0ms) != WaitResult::kUserCallback || callback_order != 2) return false;

    const auto tls = AllocateTlsHandle();
    if (tls == kInvalidTlsHandle || !SetTlsValue(tls, 0x1234)) return false;
    auto go = Event::CreateManualResetEvent(false);
    std::atomic<unsigned> entered{0}, callbacks{0};
    std::array<std::atomic<bool>, 2> results{};
    std::array<std::unique_ptr<Thread>, 2> workers;
    Thread::CreationParameters parameters;
    parameters.stack_size = 512 * 1024;
    parameters.create_suspended = true;
    const auto main_id = current_thread_system_id();
    for (unsigned i = 0; i < workers.size(); ++i) {
        workers[i] = Thread::Create(parameters, [&, i] {
            bool ok = current_thread_system_id() != main_id && GetTlsValue(tls) == 0;
            ok = SetTlsValue(tls, 0x2000 + i) && ok;
            ++entered;
            ok = Wait(go.get(), false, 2s) == WaitResult::kSuccess && ok;
            // APCs queued before resume must be delivered on this worker,
            // only when it enters the alertable sleep.
            ok = AlertableSleep(0ms) == SleepResult::kAlerted && ok;
            ok = GetTlsValue(tls) == 0x2000 + i && ok;
            if (i == 0) ok = Wait(mutant.get(), false, 1s) == WaitResult::kSuccess && ok;
            results[i] = ok;
        });
        if (!workers[i]) WorkerFailure("create");
        workers[i]->QueueUserCallback([&, i] {
            if (Thread::GetCurrentThread()->system_id() == workers[i]->system_id() && current_thread_system_id() != main_id) ++callbacks;
        });
    }
    Sleep(1ms);
    if (entered.load()) WorkerFailure("create-suspended entry ran early");
    uint32_t suspended = 0;
    if (!workers[0]->Suspend(&suspended) || suspended != 1 ||
        !workers[0]->Resume(&suspended) || suspended != 2 ||
        Wait(workers[0].get(), false, 0ms) != WaitResult::kTimeout) WorkerFailure("nested initial suspend count");
    for (auto& worker : workers)
        if (!worker->Resume(&suspended) || suspended != 1) WorkerFailure("resume");
    go->Set();
    WaitHandle* joined[] = {workers[0].get(), workers[1].get()};
    try {
        if (WaitAll(joined, 2, false, 5s) != WaitResult::kSuccess) WorkerFailure("wait-all native completion");
    } catch (...) { WorkerFailure("wait-all exception"); }
    for (auto& worker : workers) Join(worker.get());
    bool ok = results[0] && results[1] && entered == 2 && callbacks == 2 && GetTlsValue(tls) == 0x1234;
    ok = Wait(mutant.get(), false, 0ms) == WaitResult::kAbandoned && ok;
    ok = mutant->Release() && ok;
    ok = FreeTlsHandle(tls) && ok;
    ok = !SetTlsValue(tls, 7) && ok;
    REXLOG_INFO("SDK native workers / suspended start / TLS isolation / APC / waits / abandoned mutex: {}", ok ? "PASS" : "FAIL");

    if (envIsSyscallHinted(0x32)) {
        std::atomic<bool> stop{false};
        std::atomic<uint64_t> progress{0};
        auto active = Thread::Create(parameters, [&] {
            while (!stop.load()) { ++progress; Sleep(250us); }
        });
        if (!active || !active->Resume()) WorkerFailure("active suspension worker");
        Sleep(5ms);
        if (!active->Suspend(&suspended) || suspended != 0 ||
            !active->Suspend(&suspended) || suspended != 1) WorkerFailure("pause running thread");
        const auto frozen = progress.load();
        Sleep(5ms);
        if (progress != frozen || !active->Resume(&suspended) || suspended != 2) WorkerFailure("nested running suspension");
        Sleep(5ms);
        if (progress != frozen || !active->Resume(&suspended) || suspended != 1) WorkerFailure("resume running thread");
        stop = true;
        Join(active.get());
        ok = frozen > 0 && ok;
        REXLOG_INFO("Native running thread suspend/resume: {}", frozen > 0 ? "PASS" : "FAIL");
    } else {
        REXLOG_WARN("Native running thread suspend/resume: SKIP (SVC 0x32 unavailable); suspended creation remains supported");
    }

    std::atomic<bool> exit_returned{false};
    auto exiting = Thread::Create(parameters, [&] { Thread::Exit(7); exit_returned = true; });
    if (!exiting || !exiting->Resume()) WorkerFailure("self-exit worker");
    Join(exiting.get());
    ok = !exit_returned && ok;
    REXLOG_INFO("Native SDK Thread::Exit without returning to guest code: {}", !exit_returned ? "PASS" : "FAIL");

    auto timer = Timer::CreateSynchronizationTimer();
    auto manual_timer = Timer::CreateManualResetTimer();
    if (!timer || !manual_timer) return false;
    ok = timer->SetOnceAfter(5ms) && ok;
    ok = Wait(timer.get(), false, 1s) == WaitResult::kSuccess && ok;
    ok = Wait(timer.get(), false, 0ms) == WaitResult::kTimeout && ok;
    ok = manual_timer->SetOnceAfter(5ms) && ok;
    ok = Wait(manual_timer.get(), false, 1s) == WaitResult::kSuccess && ok;
    ok = Wait(manual_timer.get(), false, 0ms) == WaitResult::kSuccess && ok;
    manual_timer->Cancel();
    ok = Wait(manual_timer.get(), false, 0ms) == WaitResult::kSuccess && ok;
    std::atomic<unsigned> ticks{0};
    ok = timer->SetRepeatingAfter(2ms, 2ms, [&] { ++ticks; }) && ok;
    ok = Wait(timer.get(), false, 1s) == WaitResult::kSuccess && ok;
    ok = Wait(timer.get(), false, 1s) == WaitResult::kSuccess && ok;
    timer->Cancel();
    const auto stable = ticks.load();
    Sleep(10ms);
    ok = ticks == stable && stable > 0 && ok;
    auto self_cancelled = Event::CreateManualResetEvent(false);
    ok = timer->SetOnceAfter(5ms, [&] { timer->Cancel(); self_cancelled->Set(); }) && ok;
    ok = Wait(self_cancelled.get(), false, 1s) == WaitResult::kSuccess && ok;
    timer->Cancel();
    REXLOG_INFO("SDK native timers / recurring cancellation / self-cancellation: {}", ok ? "PASS" : "FAIL");
    return ok;
}

bool VerifyNativeGameDispatch(rex::memory::Memory& memory, const LoadedImage& image) {
    using namespace rex;
    runtime::ExportResolver exports;
    runtime::FunctionDispatcher dispatcher(&memory, &exports);
    // The real code range emitted by ReXGlue for the known local XEX.
    if (!dispatcher.InitializeFunctionTable(0x82220000, 0x0103CDB0, image.base, image.size, true) ||
        !dispatcher.SetFunction(0x82B4E130, __imp__sub_82B4E130) ||
        !dispatcher.SetFunction(0x82B4CB68, __imp__sub_82B4CB68)) return false;
    std::array<uint32_t, 2> regions{};
    for (auto& region : regions) {
        region = memory.SystemHeapAlloc(0x11000, 4096);
        if (!region) return false;
    }
    std::array<std::atomic<bool>, 2> results{};
    std::array<std::unique_ptr<thread::Thread>, 2> workers;
    thread::Thread::CreationParameters parameters;
    parameters.stack_size = 512 * 1024;
    parameters.create_suspended = true;
    for (unsigned i = 0; i < workers.size(); ++i) {
        workers[i] = thread::Thread::Create(parameters, [&, i] {
            runtime::ThreadState state(0x100 + i, regions[i] + 0xff00, regions[i] + 0x10000, &memory);
            const auto stack = state.context()->r1.u64;
            state.context()->lr = 0xABCDEF00 + i;
            runtime::ThreadState::Bind(&state);
            uint64_t arguments[] = {0xDEADBEEF};
            bool ok = dispatcher.Execute(&state, 0x82B4E130, arguments, 1) == 0;
            const auto* bytes = memory.TranslateVirtual(image.base);
            for (uint32_t offset = i * 256; offset < 65536; offset += 512) {
                const auto flags = (uint32_t(bytes[offset + 280]) << 8) | bytes[offset + 281];
                arguments[0] = image.base + offset + (i ? 0x10000000 : 0);
                ok = dispatcher.Execute(&state, 0x82B4CB68, arguments, 1) == uint64_t((flags & 0xA000) == 0xA000) && ok;
                ok = runtime::ThreadState::Get() == &state && state.context()->r1.u64 == stack &&
                     state.context()->r13.u64 == regions[i] + 0x10000 && state.context()->lr == 0xABCDEF00 + i && ok;
            }
            runtime::ThreadState::Bind(nullptr);
            results[i] = ok;
        });
        if (!workers[i]) WorkerFailure("game worker create");
    }
    for (auto& worker : workers) if (!worker->Resume()) WorkerFailure("game worker resume");
    for (auto& worker : workers) Join(worker.get());
    for (auto region : regions) memory.SystemHeapFree(region);
    const bool ok = results[0] && results[1] && !runtime::ThreadState::Get();
    REXLOG_INFO("SDK dispatcher + two Horizon workers + independent PPC ThreadState/stack/PCR: {}", ok ? "PASS" : "FAIL");
    return ok;
}
}
