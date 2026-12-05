#include <switch.h>
#include <rex/cvar.h>
#include <rex/logging.h>
#include <rex/system/xmemory.h>
#include <rex/filesystem/vfs.h>
#include <cstdio>
#include <sys/stat.h>
#include "xex_probe.h"
#include "xex_image_switch.h"
namespace rex::thread { void ShutdownSwitchTimerQueue(); }
namespace ufc3::nx {
bool VerifyExceptionResume();
bool VerifyGameImageAccess(rex::memory::Memory&, const LoadedImage&);
void SetExecutablePath(const char* path);
bool MountGameStorage(rex::filesystem::VirtualFileSystem&);
bool VerifyGameStorage(rex::filesystem::VirtualFileSystem&);
bool VerifyNativeSynchronization();
bool VerifyNativeGameDispatch(rex::memory::Memory&, const LoadedImage&);
bool ShutdownNativeThreads();
}

int main(int argc, char** argv) {
    ufc3::nx::SetExecutablePath(argc > 0 && argv ? argv[0] : nullptr);
    consoleInit(nullptr);
    mkdir("sdmc:/switch", 0777);
    mkdir("sdmc:/switch/ufc3", 0777);
    rex::LogConfig logging;
    logging.log_to_console = true;
    logging.log_file = "sdmc:/switch/ufc3/runtime.log";
    rex::InitLogging(logging);
    rex::cvar::Init(argc, argv);
    bool ready = false;
    REXLOG_INFO("UFC3 native runtime 0.5.0; game entrypoint is not executed yet");
    REXLOG_INFO("Checking native exception resume (GPR/SIMD/FP state)");
    rex::FlushLogging();
    const bool exception_ready = ufc3::nx::VerifyExceptionResume();
    REXLOG_INFO("Native exception resume: {}", exception_ready ? "PASS" : "FAIL");
    if (exception_ready) try {
        REXLOG_INFO("Starting native SDK synchronization and worker integration");
        rex::FlushLogging();
        const bool threads_ready = ufc3::nx::VerifyNativeSynchronization();
        REXLOG_INFO("SDK native threading initialization: {}", threads_ready ? "PASS" : "FAIL");
        rex::filesystem::VirtualFileSystem filesystem;
        const bool storage_ready = threads_ready && ufc3::nx::MountGameStorage(filesystem) && ufc3::nx::VerifyGameStorage(filesystem);
        REXLOG_INFO("SDK game storage initialization: {}", storage_ready ? "PASS" : "FAIL");
        rex::memory::Memory memory;
        ready = storage_ready && memory.Initialize();
        if (storage_ready) REXLOG_INFO("SDK Memory::Initialize: {}", ready ? "PASS" : "FAIL");
        else REXLOG_WARN("SDK memory initialization skipped because game storage is unavailable");
        if (ready) {
            const auto xex = ProbeXex("sdmc:/switch/ufc3/game/default.xex");
            REXLOG_INFO("XEX: {} bytes={} title={:08X}", xex.error, xex.file_size, xex.title_id);
            auto* canonical = memory.TranslatePhysical(0x1000);
            auto* physical_alias = memory.TranslateVirtual(0xA0001000);
            const auto original = *reinterpret_cast<volatile uint32_t*>(canonical);
            *reinterpret_cast<volatile uint32_t*>(canonical) = 0x12345678;
            ready = *reinterpret_cast<volatile uint32_t*>(physical_alias) == 0x12345678;
            *reinterpret_cast<volatile uint32_t*>(canonical) = original;
            REXLOG_INFO("SDK physical aliases: {}", ready ? "PASS" : "FAIL");
            if (ready) {
                ufc3::nx::LoadedImage image;
                ready = ufc3::nx::LoadOriginalXexImage(memory, filesystem, "game:\\default.xex", image);
                REXLOG_INFO("Original game image stage: {}", ready ? "PASS" : "FAIL");
                if (ready) {
                    ready = ufc3::nx::VerifyGameImageAccess(memory, image);
                    REXLOG_INFO("Recompiled UFC3 functions accessing the SDK image views: {}", ready ? "PASS" : "FAIL");
                    if (ready) {
                        REXLOG_INFO("Starting SDK function table and guest ThreadState workers");
                        rex::FlushLogging();
                        ready = ufc3::nx::VerifyNativeGameDispatch(memory, image);
                    }
                }
            }
        }
        rex::FlushLogging();
    }
    catch (const std::exception& error) {
        ready = false;
        REXLOG_ERROR("Runtime initialization exception: {}", error.what());
        rex::FlushLogging();
    }
    REXLOG_INFO("SDK memory teardown complete");
    rex::thread::ShutdownSwitchTimerQueue();
    if (!ufc3::nx::ShutdownNativeThreads()) {
        REXLOG_ERROR("Native threads still active; refusing to unload their code or TLS");
        rex::FlushLogging();
        svcExitProcess();
    }
    REXLOG_INFO("Native timer queue / thread resources teardown complete");
    rex::FlushLogging();
    std::printf("\nUFC3 runtime: %s\nAinda sem menu ou luta.\nRegistro: /switch/ufc3/runtime.log\n+: encerrar\n", ready ? "imagem carregada" : "falha de inicializacao");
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
