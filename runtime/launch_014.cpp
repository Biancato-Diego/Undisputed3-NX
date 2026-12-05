// Verify the installed runtime, then hand it to hbloader in the same session.
#include <switch.h>
#include <cerrno>
#include <cstdarg>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <ctime>
#include <sys/stat.h>
#include <unistd.h>
#include "runtime_identity.h"

namespace {
FILE* log_file = nullptr;
bool log_ok = true;
constexpr const char* target = "sdmc:/switch/ufc3/ufc3-runtime.nro";
void Log(const char* fmt, ...) {
    if (!log_file) return;
    va_list args; va_start(args, fmt); const int count = std::vfprintf(log_file, fmt, args); va_end(args);
    if (count < 0 || std::fputc('\n', log_file) == EOF || std::fflush(log_file) == EOF) log_ok = false;
}
bool VerifyRuntime() {
    struct stat info{};
    if (stat(target, &info) || uint64_t(info.st_size) != kRuntimeBytes) {
        Log("Runtime size/path FAIL: errno=%d expected=%llu actual=%lld", errno,
            static_cast<unsigned long long>(kRuntimeBytes), static_cast<long long>(info.st_size));
        std::printf("Arquivo da 0.14 ausente ou incompleto.\nExtraia as duas pastas do pacote na raiz do SD.\n");
        return false;
    }
    FILE* file = std::fopen(target, "rb");
    auto* buffer = static_cast<unsigned char*>(std::malloc(256 * 1024));
    if (!file || !buffer) {
        Log("Runtime open/buffer FAIL: errno=%d", errno);
        if (file) std::fclose(file);
        std::free(buffer); return false;
    }
    Sha256Context hash; sha256ContextCreate(&hash);
    uint64_t read = 0; bool ok = true;
    for (;;) {
        const size_t count = std::fread(buffer, 1, 256 * 1024, file);
        if (!count) { ok = !std::ferror(file); break; }
        sha256ContextUpdate(&hash, buffer, count); read += count;
        if ((read & ((8 * 1024 * 1024) - 1)) == 0) {
            std::printf("\rConferindo arquivo 0.14: %u%%", unsigned(read * 100 / kRuntimeBytes));
            consoleUpdate(nullptr);
        }
    }
    std::fclose(file); std::free(buffer);
    unsigned char actual[32]; sha256ContextGetHash(&hash, actual);
    char hex[65];
    for (unsigned i = 0; i < 32; ++i) std::snprintf(hex + 2*i, 3, "%02x", actual[i]);
    ok = ok && read == kRuntimeBytes && !std::memcmp(actual, kRuntimeSha, 32);
    Log("Runtime SHA256 %s: bytes=%llu hash=%s", ok ? "PASS" : "FAIL",
        static_cast<unsigned long long>(read), hex);
    std::printf("\rArquivo 0.14 conferido: %s           \n", ok ? "OK" : "FALHA");
    if (!ok) std::printf("O arquivo no SD nao corresponde a 0.14.\nExtraia novamente o pacote completo.\n");
    return ok;
}
}
int main() {
    consoleInit(nullptr);
    mkdir("sdmc:/switch", 0777); mkdir("sdmc:/switch/ufc3", 0777);
    log_file = std::fopen("sdmc:/switch/ufc3/boot-0.14.log", "a");
    std::printf("UFC3 0.14 - Iniciar\n\n");
    Log("\nUFC3 boot launcher 0.14-L1; timestamp=%lld", static_cast<long long>(std::time(nullptr)));
    const auto mode = appletGetAppletType();
    const Result previous = envGetLastLoadResult();
    Log("Applet type=%d; previous homebrew return=%08X; next-load supported=%d; own-process handle=%08X",
        int(mode), previous, envHasNextLoad(), envGetOwnProcessHandle());
    uint64_t total = 0, used = 0;
    const Result total_rc = svcGetInfo(&total, InfoType_TotalMemorySize, CUR_PROCESS_HANDLE, 0);
    const Result used_rc = svcGetInfo(&used, InfoType_UsedMemorySize, CUR_PROCESS_HANDLE, 0);
    Log("Process memory: total=%llu result=%08X used=%llu result=%08X",
        static_cast<unsigned long long>(total), total_rc, static_cast<unsigned long long>(used), used_rc);
    bool ready = log_file && log_ok && envHasNextLoad() &&
                 (mode == AppletType_Application || mode == AppletType_SystemApplication);
    if (!log_file || !log_ok) std::printf("Nao foi possivel gravar no SD.\n");
    if (mode != AppletType_Application && mode != AppletType_SystemApplication)
        std::printf("Abra em modo aplicacao: segure R ao abrir um jogo.\n");
    if (!envHasNextLoad()) std::printf("Este carregador nao permite abrir o runtime.\n");
    if (ready) ready = VerifyRuntime();
    struct stat game{};
    if (ready && (stat("sdmc:/switch/ufc3/game/default.xex", &game) || game.st_size != 20856832)) {
        Log("XEX path/size FAIL: errno=%d size=%lld", errno, static_cast<long long>(game.st_size));
        std::printf("Mantenha default.xex em /switch/ufc3/game/.\n"); ready = false;
    }
    if (ready) {
        FILE* runtime_log = std::fopen("sdmc:/switch/ufc3/runtime.log", "a");
        if (!runtime_log) { Log("Runtime log append FAIL: errno=%d", errno); ready = false; }
        else { std::fclose(runtime_log); Log("Runtime log append access: PASS"); }
    }
    ready = ready && log_ok;
    Log("Launcher checks: %s; target=%s", ready ? "PASS" : "FAIL", target);
    if (ready) std::printf("\nA: iniciar a 0.14\n");
    else std::printf("\nA abertura foi interrompida. Veja boot-0.14.log.\n");
    std::printf("+: sair\n\nRegistro: /switch/ufc3/boot-0.14.log\n");
    padConfigureInput(1, HidNpadStyleSet_NpadStandard);
    PadState pad; padInitializeDefault(&pad);
    while (appletMainLoop()) {
        padUpdate(&pad); const u64 pressed = padGetButtonsDown(&pad);
        if (pressed & HidNpadButton_Plus) { Log("Launcher exited by user"); break; }
        if (ready && (pressed & HidNpadButton_A)) {
            if (!log_ok) { std::printf("Falha ao gravar o registro no SD.\n"); ready = false; continue; }
            const Result rc = envSetNextLoad(target, target);
            Log("Runtime 0.14 handoff request: result=%08X; runtime has not logged entry yet", rc);
            if (R_SUCCEEDED(rc)) {
                std::fflush(log_file); fsync(fileno(log_file)); std::fclose(log_file); log_file = nullptr;
                consoleExit(nullptr);
                return 0; // Normal libnx return lets hbloader load the selected NRO.
            }
            std::printf("Nao foi possivel abrir a 0.14. Veja o registro.\n"); ready = false;
        }
        consoleUpdate(nullptr);
    }
    if (log_file) { std::fflush(log_file); fsync(fileno(log_file)); std::fclose(log_file); }
    consoleExit(nullptr); return 0;
}
