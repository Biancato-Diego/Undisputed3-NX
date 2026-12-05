#include "kernel_imports_switch.h"
#include "native_import_bindings.h"
#include "xex_image_reference.h"
#include "crypto/sha256.h"
#include <rex/runtime.h>
#include <rex/kernel/xboxkrnl/module.h>
#include <rex/kernel/xam/module.h>
#include <rex/system/user_module.h>
#include <rex/system/function_dispatcher.h>
#include <rex/logging.h>
#include <rex/thread.h>
#include <cstring>
#include <stdexcept>

namespace ufc3::nx {
void InitializeKernelModules(rex::Runtime& runtime) {
    auto* kernel = runtime.kernel_state();
    kernel->LoadKernelModule<rex::kernel::xboxkrnl::XboxkrnlModule>();
    kernel->LoadKernelModule<rex::kernel::xam::XamModule>();
    // Tables describe all ordinals, but only selected implementations become
    // callable. A linked registry entry alone must not activate a stub.
    for (const auto& table : runtime.export_resolver()->tables())
        for (auto* entry : table.exports_by_ordinal())
            if (entry && entry->type == rex::runtime::Export::Type::kFunction)
                entry->tags &= ~rex::runtime::ExportTag::kImplemented;
    REXLOG_INFO("Original xboxkrnl / xam export tables and variable storage initialized; function bindings deferred");
}
bool VerifyPatchedModuleImage(rex::Runtime& runtime, rex::system::UserModule& module) {
    if (module.xex_module()->base_address() != kExpectedImageBase ||
        module.xex_module()->image_size() != kExpectedImageSize) return false;
    auto* memory = runtime.memory();
    auto* image = memory->TranslateVirtual(kExpectedImageBase);
    sha256::SHA256 sha;
    uint32_t cursor = 0;
    for (const auto& variable : kVariableImports) {
        auto* entry = runtime.export_resolver()->GetExportByOrdinal("xboxkrnl", variable.ordinal);
        if (!entry || entry->type != rex::runtime::Export::Type::kVariable || !entry->is_implemented() || !entry->variable_ptr ||
            std::strcmp(entry->name, variable.name) ||
            uint32_t(*memory->TranslateVirtual<rex::be<uint32_t>*>(variable.address)) != entry->variable_ptr) return false;
        const uint32_t offset = variable.address - kExpectedImageBase;
        if (offset < cursor || offset + 4 > kExpectedImageSize) return false;
        sha.add(image + cursor, offset - cursor);
        const uint8_t original[] = {uint8_t(variable.original >> 24), uint8_t(variable.original >> 16),
                                    uint8_t(variable.original >> 8), uint8_t(variable.original)};
        sha.add(original, 4);
        cursor = offset + 4;
    }
    sha.add(image + cursor, kExpectedImageSize - cursor);
    const bool ok = sha.getHash() == kExpectedImageSha256;
    REXLOG_INFO("Original SDK variable import patching / normalized image SHA256 (13 variable slots): {}", ok ? "PASS" : "FAIL");
    return ok;
}
bool BindTitleImports(rex::Runtime& runtime, rex::system::UserModule& module) {
    unsigned bound = 0;
    for (unsigned i = 0; i < kNativeImportCount; ++i) {
        const auto& binding = kNativeImports[i];
        bool found = false;
        for (const auto& library : *module.xex_module()->import_libraries()) {
            if (library.name != binding.library) continue;
            for (const auto& imported : library.imports)
                if (imported.ordinal == binding.ordinal && imported.thunk_address == binding.thunk) found = true;
        }
        auto* entry = runtime.export_resolver()->GetExportByOrdinal(binding.library, binding.ordinal);
        if (!found || !entry || entry->type != rex::runtime::Export::Type::kFunction ||
            std::strcmp(entry->name, binding.name) || (entry->tags & rex::runtime::ExportTag::kStub) ||
            !runtime.function_dispatcher()->SetFunction(binding.thunk, binding.function)) return false;
        entry->tags |= rex::runtime::ExportTag::kImplemented;
        ++bound;
    }
    REXLOG_INFO("Title import bindings: {} functions + 13 variables; {} imports remain unbound", bound, 285 - bound - 13);
    return bound == kNativeImportCount;
}
bool VerifyKernelModuleGlobals(rex::Runtime& runtime, rex::system::UserModule& module) {
    using namespace rex::system;
    auto* memory = runtime.memory();
    const auto globals = runtime.kernel_state()->GetKernelGuestGlobals();
    auto xbox = runtime.kernel_state()->GetKernelModule("xboxkrnl.exe");
    auto variable = [&](uint16_t ordinal) { return xbox->GetProcAddressByOrdinal(ordinal); };
    const auto executable = variable(0x193), hardware = variable(0x156), timestamp = variable(0xAD);
    if (!executable || !hardware || !timestamp ||
        uint32_t(*memory->TranslateVirtual<rex::be<uint32_t>*>(executable)) != module.hmodule_ptr() ||
        variable(0x1B) != globals + offsetof(KernelGuestGlobals, ExThreadObjectType) ||
        variable(0x17) != globals + offsetof(KernelGuestGlobals, ExSemaphoreObjectType) ||
        memory->TranslateVirtual(hardware)[4] != 6) return false;
    const auto before = uint32_t(*memory->TranslateVirtual<rex::be<uint32_t>*>(timestamp + 16));
    bool advanced = false;
    for (unsigned attempt = 0; attempt < 50 && !advanced; ++attempt) {
        rex::thread::Sleep(std::chrono::milliseconds(10));
        advanced = uint32_t(*memory->TranslateVirtual<rex::be<uint32_t>*>(timestamp + 16)) != before;
    }
    REXLOG_INFO("Original kernel variable contents / executable HMODULE / timestamp timer: {}", advanced ? "PASS" : "FAIL");
    return advanced;
}
void InvokeTitleImport(const char* name, PPCContext& context, uint8_t* base) {
    for (unsigned i = 0; i < kNativeImportCount; ++i) {
        const auto& binding = kNativeImports[i];
        if (std::strcmp(name, binding.name)) continue;
        auto* runtime = rex::Runtime::instance();
        auto* function = runtime ? runtime->function_dispatcher()->GetFunction(binding.thunk) : nullptr;
        if (!function || function != binding.function) throw std::runtime_error("Title import is not bound to its selected implementation");
        function(context, base);
        return;
    }
    throw std::runtime_error("Title import is outside the supported selection");
}
}
