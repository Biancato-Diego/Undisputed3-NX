#pragma once
#include <cstdint>
struct PPCContext;
namespace rex { class Runtime; namespace system { class UserModule; } }
namespace ufc3::nx {
void InitializeKernelModules(rex::Runtime& runtime);
bool VerifyPatchedModuleImage(rex::Runtime& runtime, rex::system::UserModule& module);
bool BindTitleImports(rex::Runtime& runtime, rex::system::UserModule& module);
bool VerifyKernelModuleGlobals(rex::Runtime& runtime, rex::system::UserModule& module);
void InvokeTitleImport(const char* name, PPCContext& context, uint8_t* base);
}
