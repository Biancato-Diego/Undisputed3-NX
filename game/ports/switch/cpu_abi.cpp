// Compile the actual ReXGlue PPC support headers for Horizon/AArch64.
// No runtime stubs: unresolved services must be implemented before linking a game.
#include <rex/ppc.h>
#include <rex/platform.h>
static_assert(REX_PLATFORM_SWITCH == 1);
static_assert(REX_ARCH_ARM64 == 1);
static_assert(sizeof(void*) == 8);
static_assert(sizeof(rex::ppc::Register) == 8);
extern "C" unsigned ufc3_switch_ppc_context_size() { return sizeof(PPCContext); }
