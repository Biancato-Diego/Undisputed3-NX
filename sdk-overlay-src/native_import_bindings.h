// Generated from explicit supported-call selection and verified local XEX metadata.
#pragma once
#include <rex/ppc/func.h>
#include <cstdint>
namespace ufc3::nx {
struct NativeImportBinding { const char* library; const char* name; uint16_t ordinal; uint32_t thunk; PPCFunc* function; };
struct VariableImportReference { const char* name; uint16_t ordinal; uint32_t address; uint32_t original; };
extern const NativeImportBinding kNativeImports[];
extern const unsigned kNativeImportCount;
inline constexpr VariableImportReference kVariableImports[] = {
    {"ExLoadedCommandLine", 430, 0x82000798, 0x101AE},
    {"XexExecutableModuleHandle", 403, 0x820007A0, 0x10193},
    {"XboxHardwareInfo", 342, 0x820007A8, 0x10156},
    {"KeTimeStampBundle", 173, 0x8200083C, 0x100AD},
    {"VdHSIOCalibrationLock", 449, 0x82000878, 0x101C1},
    {"VdGpuClockInMHz", 448, 0x82000890, 0x101C0},
    {"KeDebugMonitorData", 89, 0x820008C4, 0x10059},
    {"XboxKrnlVersion", 344, 0x820008CC, 0x10158},
    {"ExThreadObjectType", 27, 0x820008DC, 0x1001B},
    {"KeCertMonitorData", 614, 0x82000924, 0x10266},
    {"ExSemaphoreObjectType", 23, 0x82000964, 0x10017},
    {"VdGlobalXamDevice", 447, 0x82000A28, 0x101BF},
    {"VdGlobalDevice", 446, 0x82000A2C, 0x101BE},
};
}
