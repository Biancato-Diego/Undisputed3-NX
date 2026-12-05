// Kernel-core integration target. Its NRO is emitted only by the dedicated
// builder after the Runtime/KernelState link and artifact checks pass.
#include <switch.h>
#include <rex/runtime.h>
#include <rex/logging.h>
#include <rex/cvar.h>
#include <exception>
#include <rex/system/xevent.h>
#include <rex/system/xsemaphore.h>
#include <rex/thread/mutex.h>
#include <rex/thread/fiber.h>
#include "host_path_switch.h"
#include <cstdio>
#include <sys/stat.h>

namespace rex::thread { void ShutdownSwitchTimerQueue(); }
namespace ufc3::nx { bool ShutdownNativeThreads(); }
namespace {
using rex::X_STATUS;
bool KernelObjects(rex::system::KernelState& kernel) {
    using namespace rex::system;
    bool ok = true;
    uint64_t zero_timeout = 0;
    object_ref<XEvent> event(new XEvent(&kernel));
    event->Initialize(true, false);
    const auto handle = event->handle();
    {
        auto lock = rex::thread::global_critical_region::AcquireDirect();
        auto found = kernel.object_table()->LookupObject<XEvent>(handle);
        ok = found && found.get() == event.get();
    }
    ok = event->Wait(0, 0, 0, &zero_timeout) == X_STATUS_TIMEOUT && ok;
    event->Set(0, false);
    ok = event->Wait(0, 0, 0, &zero_timeout) == X_STATUS_SUCCESS && ok;
    ok = event->Wait(0, 0, 0, &zero_timeout) == X_STATUS_SUCCESS && ok;
    uint32_t type = 9, state = 9;
    event->Query(&type, &state);
    ok = type == 0 && state == 1 && ok;
    event->Reset();
    ok = event->Wait(0, 0, 0, &zero_timeout) == X_STATUS_TIMEOUT && ok;
    ok = event->Delete() == X_STATUS_SUCCESS && ok;
    {
        auto lock = rex::thread::global_critical_region::AcquireDirect();
        ok = !kernel.object_table()->LookupObject<XEvent>(handle) && ok;
    }
    event.reset();
    object_ref<XSemaphore> semaphore(new XSemaphore(&kernel));
    if (!semaphore->Initialize(1, 2)) return false;
    ok = semaphore->Wait(0, 0, 0, &zero_timeout) == X_STATUS_SUCCESS && ok;
    ok = semaphore->Wait(0, 0, 0, &zero_timeout) == X_STATUS_TIMEOUT && ok;
    int32_t previous = -1;
    ok = semaphore->ReleaseSemaphore(2, &previous) && previous == 0 && ok;
    ok = semaphore->Wait(0, 0, 0, &zero_timeout) == X_STATUS_SUCCESS && ok;
    ok = semaphore->Wait(0, 0, 0, &zero_timeout) == X_STATUS_SUCCESS && ok;
    ok = semaphore->Wait(0, 0, 0, &zero_timeout) == X_STATUS_TIMEOUT && ok;
    ok = semaphore->Delete() == X_STATUS_SUCCESS && ok;
    REXLOG_INFO("Kernel XEvent / XSemaphore / ObjectTable handle lifecycle: {}", ok ? "PASS" : "FAIL");
    return ok;
}
}

int main(int argc, char** argv) {
    consoleInit(nullptr);
    mkdir("sdmc:/switch", 0777);
    mkdir("sdmc:/switch/ufc3", 0777);
    rex::LogConfig logging;
    logging.log_to_console = true;
    logging.log_file = "sdmc:/switch/ufc3/runtime.log";
    rex::InitLogging(logging);
    rex::cvar::Init(argc, argv);
    bool ready = false;
    REXLOG_INFO("UFC3 native runtime 0.6.0; kernel-core stage; game entrypoint is not executed");
    REXLOG_INFO("Starting original Runtime::Setup / KernelState in tool mode without builtin modules");
    rex::FlushLogging();
    try {
        const auto game_path = ufc3::nx::AbsoluteHostPath("sdmc:/switch/ufc3/game");
        if (game_path != std::filesystem::path("sdmc:/switch/ufc3/game"))
            throw std::runtime_error("Horizon SD root normalization mismatch");
        REXLOG_INFO("Horizon device-prefixed absolute path: PASS");
        auto* root = rex::thread::Fiber::ConvertCurrentThread();
        ready = root && rex::thread::Fiber::Current() == root;
        if (root) root->Destroy();
        ready = ready && !rex::thread::Fiber::Current();
        REXLOG_INFO("Host root-fiber identity lifecycle (no context switch): {}", ready ? "PASS" : "FAIL");
        rex::Runtime runtime("sdmc:/switch/ufc3/game", "sdmc:/switch/ufc3/user");
        rex::RuntimeConfig config;
        config.tool_mode = true;
        const auto status = runtime.Setup(std::move(config));
        ready = ready && status == 0 && runtime.kernel_state() && runtime.memory() &&
                rex::system::KernelState::shared() == runtime.kernel_state() &&
                runtime.kernel_state()->GetKernelGuestGlobals() != 0;
        REXLOG_INFO("Original Runtime::Setup / KernelState singleton: {} (status {:08X})",
                    ready ? "PASS" : "FAIL", status);
        if (ready) {
            REXLOG_INFO("Starting real Xbox kernel object lifecycle checks");
            rex::FlushLogging();
            ready = KernelObjects(*runtime.kernel_state());
        }
        // No title image or builtin xboxkrnl/xam module is loaded here.
        runtime.Shutdown();
        ready = !rex::Runtime::instance() && !rex::system::KernelState::shared() && ready;
        REXLOG_INFO("Original Runtime / KernelState / memory teardown: {}", ready ? "PASS" : "FAIL");
    } catch (const std::exception& error) {
        ready = false;
        REXLOG_ERROR("Kernel core initialization exception: {}", error.what());
    }
    rex::thread::ShutdownSwitchTimerQueue();
    if (!ufc3::nx::ShutdownNativeThreads()) {
        REXLOG_ERROR("Native threads remain active after kernel shutdown");
        rex::FlushLogging();
        svcExitProcess();
    }
    REXLOG_INFO("Kernel-core stage complete: {}", ready ? "PASS" : "FAIL");
    rex::FlushLogging();
    std::printf("\nUFC3 kernel core: %s\nAinda sem menu ou luta.\nRegistro: /switch/ufc3/runtime.log\n+: encerrar\n", ready ? "pronto" : "falha");
    padConfigureInput(1, HidNpadStyleSet_NpadStandard);
    PadState pad;
    padInitializeDefault(&pad);
    while (appletMainLoop()) {
        padUpdate(&pad);
        if (padGetButtonsDown(&pad) & HidNpadButton_Plus) break;
        consoleUpdate(nullptr);
    }
    rex::ShutdownLogging();
    consoleExit(nullptr);
    return ready ? 0 : 1;
}
