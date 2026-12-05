#include <switch.h>
#include <rex/ppc/context.h>
#include <array>
#include <stdio.h>
#include <sys/stat.h>
#include "alias_arena_switch.h"
#include "xex_probe.h"

// These bodies are linked from the actual generated UFC3 ARM64 archive.
extern "C" void __imp__sub_82B4E130(PPCContext&, uint8_t*);
extern "C" void __imp__sub_82B4CB68(PPCContext&, uint8_t*);

static char report[8192];
static bool SaveReport() {
    mkdir("sdmc:/switch", 0777); mkdir("sdmc:/switch/ufc3", 0777);
    FILE* log = fopen("sdmc:/switch/ufc3/bootstrap.txt", "w");
    if (!log) return false;
    const bool written = fputs(report, log) >= 0;
    return fclose(log) == 0 && written;
}
static void Run() {
    FILE* output = fmemopen(report, sizeof(report), "w");
    if (!output) return;
    fprintf(output, "UFC3 - runtime bootstrap 0.2\nNao inicia menus ou luta.\n\n");
    // Exercise the linked guest code even if loader mapping capabilities are
    // unavailable. A second execution below uses actual guest address aliases.
    alignas(32) std::array<uint8_t, 4096> scratch{};
    PPCContext plain{};
    plain.r3.u64 = 0xDEADBEEF;
    __imp__sub_82B4E130(plain, scratch.data());
    bool direct_cpu = plain.r3.u64 == 0;
    scratch[280] = 0xA0;
    plain.r3.u64 = 0;
    __imp__sub_82B4CB68(plain, scratch.data());
    direct_cpu = direct_cpu && plain.r3.u64 == 1;
    scratch[280] = 0;
    plain.r3.u64 = 0;
    __imp__sub_82B4CB68(plain, scratch.data());
    direct_cpu = direct_cpu && plain.r3.u64 == 0;
    fprintf(output, "Execucao direta de duas funcoes UFC3: %s\n", direct_cpu ? "PASS" : "FAIL");
    fprintf(output, "Modo aplicacao: %s\n", appletGetAppletType() == AppletType_Application ? "sim" : "nao");
    fprintf(output, "Handle real: 0x%08X | heap do loader: %s\n", envGetOwnProcessHandle(), envHasHeapOverride() ? "sim" : "nao");
    for (unsigned svc : {0x73u, 0x74u, 0x75u, 0x77u, 0x78u})
        fprintf(output, "SVC 0x%02X: %s\n", svc, envIsSyscallHinted(svc) ? "disponivel" : "indisponivel");
    ufc3::nx::AliasArena arena;
    bool ok = arena.Initialize();
    fprintf(output, "Reserva 4.5 GiB virtual: %s (%s, 0x%08X)\n", ok ? "PASS" : "FAIL", arena.stage(), arena.last_result());
    if (ok) {
        bool rejected = !arena.Commit(1, 0x1000) &&
                        !arena.Commit(ufc3::nx::AliasArena::kSize, 0x1000) &&
                        !arena.Alias(0xA0000000ull, 0x100000000ull, 0x1000);
        fprintf(output, "Intervalos invalidos/fonte nao alocada rejeitados: %s\n", rejected ? "PASS" : "FAIL");
        ok = rejected;
    }
    if (ok) {
        ok = arena.Commit(0x100000000ull, 0x10000) &&
             arena.Alias(0xA0000000ull, 0x100000000ull, 0x10000) &&
             arena.Alias(0xC0000000ull, 0x100000000ull, 0x10000) &&
             arena.Alias(0xE0000000ull, 0x100001000ull, 0xF000) &&
             arena.Alias(0x7F000000ull, 0x100000000ull, 0x10000);
        fprintf(output, "Aliases fisicos A/C/E/7F: %s (%s, 0x%08X)\n", ok ? "PASS" : "FAIL", arena.stage(), arena.last_result());
    }
    if (ok) {
        auto* raw = reinterpret_cast<volatile uint32_t*>(arena.base() + 0x100000000ull);
        auto* a = reinterpret_cast<volatile uint32_t*>(arena.base() + 0xA0000000ull);
        auto* c = reinterpret_cast<volatile uint32_t*>(arena.base() + 0xC0000000ull);
        auto* e = reinterpret_cast<volatile uint32_t*>(arena.base() + 0xE0000000ull);
        auto* gpu = reinterpret_cast<volatile uint32_t*>(arena.base() + 0x7F000000ull);
        raw[0] = 0x12345678;
        ok = a[0] == raw[0] && c[0] == raw[0] && gpu[0] == raw[0];
        e[0] = 0xA5C3E17B;
        ok = ok && raw[0x1000 / 4] == e[0] && a[0x1000 / 4] == e[0];
        c[0] = 0x87654321;
        ok = ok && raw[0] == 0x87654321;
        fprintf(output, "Coerencia de leitura/escrita entre aliases: %s\n", ok ? "PASS" : "FAIL");
    }
    if (ok) {
        ok = arena.Commit(0x80000000ull, 0x10000) &&
             arena.Alias(0x90000000ull, 0x80000000ull, 0x10000);
        fprintf(output, "Aliases XEX 8000/9000: %s (%s, 0x%08X)\n", ok ? "PASS" : "FAIL", arena.stage(), arena.last_result());
    }
    if (ok) {
        PPCContext ctx{};
        ctx.r3.u64 = 0xDEADBEEF;
        __imp__sub_82B4E130(ctx, arena.base());
        bool cpu = ctx.r3.u64 == 0;
        auto* bytes = arena.base() + 0x80000000ull;
        bytes[280] = 0xA0; bytes[281] = 0;
        ctx.r3.u64 = 0x80000000;
        __imp__sub_82B4CB68(ctx, arena.base());
        cpu = cpu && ctx.r3.u64 == 1;
        bytes[280] = 0;
        ctx.r3.u64 = 0x90000000;
        __imp__sub_82B4CB68(ctx, arena.base());
        cpu = cpu && ctx.r3.u64 == 0;
        ok = cpu;
        fprintf(output, "Duas funcoes reais UFC3 (GPR + memoria BE): %s\n", cpu ? "PASS" : "FAIL");
        // RW aliases are not assumed to support hardware write-watch/RO pages.
        Result permission = svcSetMemoryPermission(arena.base() + 0x90000000ull, 0x1000, Perm_R);
        fprintf(output, "Protecao RO de alias: 0x%08X (capacidade separada)\n", permission);
    }
    fprintf(output, "Backing fisico alocado: %zu KiB\n", arena.committed_bytes() / 1024);
    bool released = arena.Shutdown();
    fprintf(output, "Desmontagem: %s (%s, 0x%08X)\n", released ? "PASS" : "FAIL", arena.stage(), arena.last_result());
    fprintf(output, "Resultado CPU/memoria: %s\n", direct_cpu && ok && released ? "PASS" : "FAIL");
    fprintf(output, "RO/write-watch e GPU ainda nao integrados.\n\n");
    const auto xex = ProbeXex("sdmc:/switch/ufc3/game/default.xex");
    fprintf(output, "XEX no SD: %s\n", xex.error);
    fprintf(output, "A: repetir | X: gravar bootstrap.txt | +: sair\n");
    fclose(output);
    // Persist before the arena destructor: if a kernel mapping cannot be
    // released, process exit is safer than unloading an NRO with locked pages.
    const bool saved = SaveReport();
    consoleClear();
    printf("%s", report);
    printf(saved ? "Relatorio salvo automaticamente.\n" : "Falha ao salvar relatorio no SD.\n");
}
int main(int, char**) {
    consoleInit(nullptr);
    padConfigureInput(1, HidNpadStyleSet_NpadStandard);
    PadState pad;
    padInitializeDefault(&pad);
    Run();
    while (appletMainLoop()) {
        padUpdate(&pad);
        auto down = padGetButtonsDown(&pad);
        if (down & HidNpadButton_Plus) break;
        if (down & HidNpadButton_A) Run();
        if (down & HidNpadButton_X) {
            printf(SaveReport() ? "bootstrap.txt salvo.\n" : "Erro ao gravar bootstrap.txt.\n");
        }
        consoleUpdate(nullptr);
    }
    consoleExit(nullptr);
    return 0;
}
