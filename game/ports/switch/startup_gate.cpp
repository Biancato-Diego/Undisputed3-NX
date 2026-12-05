#include "startup_gate.h"
#include "native_import_bindings.h"
#include "fault_report_switch.h"
#include <rex/ppc/context.h>
#include <rex/logging.h>
#include <switch.h>
#include <cstring>

namespace ufc3::nx {
[[noreturn]] void UnsupportedGuestImport(const char* name, PPCContext& ctx) {
    RecordBlockedGuestImport(name, ctx);
    REXLOG_ERROR("UFC3 startup stopped: unsupported import {} (LR={:08X}, r3={:08X}, r4={:08X})",
                 name, uint32_t(ctx.lr), ctx.r3.u32, ctx.r4.u32);
    REXLOG_ERROR("No success value was returned; stopping the process before live guest code can be unloaded");
    rex::FlushLogging();
    svcExitProcess(); __builtin_unreachable();
}
void RequireSupportedGuestImport(const char* name, PPCContext& context) {
    const char* plain = std::strncmp(name, "__imp__", 7) ? name : name + 7;
    for (unsigned i = 0; i < kNativeImportCount; ++i)
        if (!std::strcmp(plain, kNativeImports[i].name)) {
            RecordGuestImportForFault(name, context);
            return;
        }
    UnsupportedGuestImport(name, context);
}
}
