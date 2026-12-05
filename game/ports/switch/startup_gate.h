#pragma once
#include <cstdint>
struct PPCContext;
namespace ufc3::nx {
void RequireSupportedGuestImport(const char* name, PPCContext& context);
[[noreturn]] void UnsupportedGuestImport(const char* name, PPCContext& context);
}
