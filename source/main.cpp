#include <switch.h>
#include <stdio.h>
#include <sys/stat.h>
#include "target_profile.h"
#include "xex_probe.h"

struct ClockReading { u32 hz; Result rc; };

static ClockReading ReadClock(PcvModule module, PcvModuleId id) {
    ClockReading result{};
    if (hosversionAtLeast(8, 0, 0)) {
        result.rc = clkrstInitialize();
        if (R_FAILED(result.rc)) return result;
        ClkrstSession session{};
        result.rc = clkrstOpenSession(&session, id, 3);
        if (R_SUCCEEDED(result.rc)) {
            result.rc = clkrstGetClockRate(&session, &result.hz);
            clkrstCloseSession(&session);
        }
        clkrstExit();
    } else {
        result.rc = pcvInitialize();
        if (R_FAILED(result.rc)) return result;
        result.rc = pcvGetClockRate(module, &result.hz);
        pcvExit();
    }
    return result;
}

static void PrintClock(FILE* out, const char* name, ClockReading c, u32 target) {
    if (R_SUCCEEDED(c.rc))
        fprintf(out, "%s: %.1f MHz | alvo %.1f MHz\n", name, c.hz / 1e6, target / 1e6);
    else fprintf(out, "%s: indisponivel (0x%08X) | alvo %.1f MHz\n", name, c.rc, target / 1e6);
}

static void Report(FILE* out) {
    fprintf(out, "UFC3 Switch - diagnostico 0.1\n");
    fprintf(out, "ETAPA INICIAL: este programa NAO executa o jogo.\n\n");
    const auto type = appletGetAppletType();
    fprintf(out, "Modo: %s (tipo %d)\n", type == AppletType_Application ||
        type == AppletType_SystemApplication ? "aplicacao" : "applet / memoria limitada", int(type));
    u64 total = 0, used = 0;
    Result tr = svcGetInfo(&total, InfoType_TotalMemorySize, CUR_PROCESS_HANDLE, 0);
    Result ur = svcGetInfo(&used, InfoType_UsedMemorySize, CUR_PROCESS_HANDLE, 0);
    if (R_SUCCEEDED(tr) && R_SUCCEEDED(ur))
        fprintf(out, "Memoria processo: %.1f MiB limite, %.1f MiB usada\n", total / 1048576.0, used / 1048576.0);
    else fprintf(out, "Memoria indisponivel: 0x%08X / 0x%08X\n", tr, ur);
    PrintClock(out, "CPU", ReadClock(PcvModule_CpuBus, PcvModuleId_CpuBus), kTargetCpuHz);
    PrintClock(out, "GPU", ReadClock(PcvModule_GPU, PcvModuleId_GPU), kTargetGpuHz);
    PrintClock(out, "RAM", ReadClock(PcvModule_EMC, PcvModuleId_EMC), kTargetEmcHz);
    fprintf(out, "Clocks apenas consultados; nenhum ajuste aplicado.\n\n");
    const auto xex = ProbeXex(kGamePath);
    fprintf(out, "Arquivo: %s\nEstado: %s\n", kGamePath, xex.error);
    if (xex.valid) {
        fprintf(out, "Tamanho: %llu bytes\n", (unsigned long long)xex.file_size);
        fprintf(out, "Entry: %08X | Base: %08X\n", xex.entry_point, xex.image_base);
        if (xex.has_title_id) fprintf(out, "Title ID: %08X (%s)\n", xex.title_id,
            xex.title_id == kUfcTitleId ? "UFC3 esperado" : "diferente do esperado");
        else fprintf(out, "Title ID ausente; compatibilidade nao determinada.\n");
    }
    fprintf(out, "\nPendencias: codigo PPC gerado, runtime Horizon, GPU, audio.\n");
    fprintf(out, "A: repetir diagnostico | X: salvar log | +: sair\n");
}

int main(int, char**) {
    consoleInit(nullptr);
    padConfigureInput(1, HidNpadStyleSet_NpadStandard);
    PadState pad;
    padInitializeDefault(&pad);
    Report(stdout);
    while (appletMainLoop()) {
        padUpdate(&pad);
        const u64 down = padGetButtonsDown(&pad);
        if (down & HidNpadButton_Plus) break;
        if (down & HidNpadButton_A) { consoleClear(); Report(stdout); }
        if (down & HidNpadButton_X) {
            mkdir("sdmc:/switch", 0777);
            mkdir("sdmc:/switch/ufc3", 0777);
            FILE* log = fopen(kLogPath, "w");
            if (log) { Report(log); int rc = fclose(log); printf(rc == 0 ? "Log salvo.\n" : "Erro ao gravar log.\n"); }
            else printf("Nao foi possivel abrir o log.\n");
        }
        printf("\x1b[25;1HBotoes: %016llX  L(%6d,%6d) R(%6d,%6d)   ",
            (unsigned long long)padGetButtons(&pad),
            padGetStickPos(&pad, 0).x, padGetStickPos(&pad, 0).y,
            padGetStickPos(&pad, 1).x, padGetStickPos(&pad, 1).y);
        consoleUpdate(nullptr);
    }
    consoleExit(nullptr);
    return 0;
}
