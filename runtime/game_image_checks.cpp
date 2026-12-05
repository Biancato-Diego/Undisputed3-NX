#include <rex/ppc/context.h>
#include <rex/system/xmemory.h>
#include "xex_image_switch.h"

// Link the original generated implementations, without kernel import stubs.
extern "C" void __imp__sub_82B4E130(PPCContext&, uint8_t*);
extern "C" void __imp__sub_82B4CB68(PPCContext&, uint8_t*);

namespace ufc3::nx {
bool VerifyGameImageAccess(rex::memory::Memory& memory, const LoadedImage& image) {
    if (image.size < 65536 + 280) return false;
    PPCContext context{};
    context.r3.u64 = 0xDEADBEEF;
    __imp__sub_82B4E130(context, memory.virtual_membase());
    if (context.r3.u64) return false;
    // Exercise big-endian reads on untouched image bytes through both XEX
    // views. This is an integration check, not execution of the title entry.
    const auto* bytes = memory.TranslateVirtual(image.base);
    for (uint32_t offset = 0; offset < 65536; offset += 256) {
        const uint32_t flags = (uint32_t(bytes[offset + 280]) << 8) | bytes[offset + 281];
        const uint64_t expected = (flags & 0xA000) == 0xA000 ? 1 : 0;
        for (uint32_t alias : {0u, 0x10000000u}) {
            context.r3.u64 = image.base + offset + alias;
            __imp__sub_82B4CB68(context, memory.virtual_membase());
            if (context.r3.u64 != expected) return false;
        }
    }
    return true;
}
}
