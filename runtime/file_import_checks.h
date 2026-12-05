#pragma once
#include <cstdint>
struct PPCContext;
namespace rex { class Runtime; }
namespace ufc3::nx {
bool PrepareFileImportChecks(rex::Runtime& runtime);
bool VerifyFileImports(PPCContext& context, uint8_t* base, unsigned worker_index);
}
