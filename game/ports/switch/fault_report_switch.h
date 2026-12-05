#pragma once
#include <cstdint>
struct PPCContext;
namespace ufc3::nx {
// Open and verify the emergency file before any original title code runs.
bool InitializeNativeFaultReport();
bool VerifyExceptionResume();
bool ArmNativeFaultReportForTitle();
void RecordNativeTermination(const char* reason, uint64_t code, uintptr_t caller,
                             uintptr_t address = 0, uintptr_t size = 0) noexcept;
void RecordGuestImportForFault(const char* name, const PPCContext& context) noexcept;
void RecordBlockedGuestImport(const char* name, const PPCContext& context) noexcept;
}
