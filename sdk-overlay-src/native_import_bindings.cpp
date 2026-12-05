#include "native_import_bindings.h"
extern "C" {
void __imp__ExCreateThread(PPCContext&, uint8_t*);
void __imp__ExTerminateThread(PPCContext&, uint8_t*);
void __imp__NtResumeThread(PPCContext&, uint8_t*);
void __imp__KeTlsAlloc(PPCContext&, uint8_t*);
void __imp__KeTlsFree(PPCContext&, uint8_t*);
void __imp__KeTlsGetValue(PPCContext&, uint8_t*);
void __imp__KeTlsSetValue(PPCContext&, uint8_t*);
void __imp__NtCreateEvent(PPCContext&, uint8_t*);
void __imp__NtSetEvent(PPCContext&, uint8_t*);
void __imp__NtClearEvent(PPCContext&, uint8_t*);
void __imp__NtWaitForSingleObjectEx(PPCContext&, uint8_t*);
void __imp__NtClose(PPCContext&, uint8_t*);
void __imp__NtAllocateVirtualMemory(PPCContext&, uint8_t*);
void __imp__NtFreeVirtualMemory(PPCContext&, uint8_t*);
void __imp__NtQueryVirtualMemory(PPCContext&, uint8_t*);
void __imp__RtlInitializeCriticalSection(PPCContext&, uint8_t*);
void __imp__RtlEnterCriticalSection(PPCContext&, uint8_t*);
void __imp__RtlLeaveCriticalSection(PPCContext&, uint8_t*);
void __imp__XGetLanguage(PPCContext&, uint8_t*);
void __imp__XamGetExecutionId(PPCContext&, uint8_t*);
void __imp__NtCreateFile(PPCContext&, uint8_t*);
void __imp__NtOpenFile(PPCContext&, uint8_t*);
void __imp__NtReadFile(PPCContext&, uint8_t*);
void __imp__NtQueryInformationFile(PPCContext&, uint8_t*);
void __imp__NtSetInformationFile(PPCContext&, uint8_t*);
void __imp__NtQueryFullAttributesFile(PPCContext&, uint8_t*);
void __imp__NtQueryDirectoryFile(PPCContext&, uint8_t*);
void __imp__DbgPrint(PPCContext&, uint8_t*);
void __imp__ExGetXConfigSetting(PPCContext&, uint8_t*);
void __imp__XGetAVPack(PPCContext&, uint8_t*);
void __imp__XexCheckExecutablePrivilege(PPCContext&, uint8_t*);
void __imp__KeGetCurrentProcessType(PPCContext&, uint8_t*);
void __imp__RtlImageXexHeaderField(PPCContext&, uint8_t*);
void __imp__RtlInitializeCriticalSectionAndSpinCount(PPCContext&, uint8_t*);
void __imp__KeQuerySystemTime(PPCContext&, uint8_t*);
void __imp__KeQueryPerformanceFrequency(PPCContext&, uint8_t*);
void __imp__XexLoadImage(PPCContext&, uint8_t*);
void __imp__XexGetModuleHandle(PPCContext&, uint8_t*);
void __imp__XexGetProcedureAddress(PPCContext&, uint8_t*);
void __imp__XexUnloadImage(PPCContext&, uint8_t*);
void __imp__RtlNtStatusToDosError(PPCContext&, uint8_t*);
void __imp__RtlTimeToTimeFields(PPCContext&, uint8_t*);
void __imp__RtlTimeFieldsToTime(PPCContext&, uint8_t*);
void __imp__XMsgInProcessCall(PPCContext&, uint8_t*);
void __imp__XamContentGetLicenseMask(PPCContext&, uint8_t*);
void __imp__XMsgStartIORequest(PPCContext&, uint8_t*);
void __imp__XMsgStartIORequestEx(PPCContext&, uint8_t*);
void __imp__RtlInitAnsiString(PPCContext&, uint8_t*);
void __imp__RtlInitUnicodeString(PPCContext&, uint8_t*);
void __imp__RtlMultiByteToUnicodeN(PPCContext&, uint8_t*);
void __imp__RtlUnicodeToMultiByteN(PPCContext&, uint8_t*);
void __imp__MmAllocatePhysicalMemoryEx(PPCContext&, uint8_t*);
void __imp__MmFreePhysicalMemory(PPCContext&, uint8_t*);
void __imp__MmGetPhysicalAddress(PPCContext&, uint8_t*);
void __imp__MmQueryAllocationSize(PPCContext&, uint8_t*);
void __imp__MmQueryAddressProtect(PPCContext&, uint8_t*);
void __imp__FscSetCacheElementCount(PPCContext&, uint8_t*);
void __imp__XGetVideoMode(PPCContext&, uint8_t*);
void __imp__XGetGameRegion(PPCContext&, uint8_t*);
void __imp__KeDelayExecutionThread(PPCContext&, uint8_t*);
void __imp__NtCreateSemaphore(PPCContext&, uint8_t*);
void __imp__NtReleaseSemaphore(PPCContext&, uint8_t*);
void __imp__ObReferenceObjectByHandle(PPCContext&, uint8_t*);
void __imp__ObDereferenceObject(PPCContext&, uint8_t*);
void __imp__KeSetAffinityThread(PPCContext&, uint8_t*);
void __imp__KeSetBasePriorityThread(PPCContext&, uint8_t*);
void __imp__KeWaitForSingleObject(PPCContext&, uint8_t*);
void __imp__XamInputGetCapabilities(PPCContext&, uint8_t*);
void __imp__XamInputGetState(PPCContext&, uint8_t*);
void __imp__XamInputSetState(PPCContext&, uint8_t*);
void __imp__XamInputGetKeystrokeEx(PPCContext&, uint8_t*);
void __imp__RtlRaiseException(PPCContext&, uint8_t*);
void __imp__NtWaitForMultipleObjectsEx(PPCContext&, uint8_t*);
void __imp__KeEnterCriticalRegion(PPCContext&, uint8_t*);
void __imp__KeLeaveCriticalRegion(PPCContext&, uint8_t*);
void __imp__NtCreateMutant(PPCContext&, uint8_t*);
void __imp__NtReleaseMutant(PPCContext&, uint8_t*);
void __imp__NtSuspendThread(PPCContext&, uint8_t*);
void __imp__NtCreateTimer(PPCContext&, uint8_t*);
void __imp__NtSetTimerEx(PPCContext&, uint8_t*);
void __imp__NtCancelTimer(PPCContext&, uint8_t*);
void __imp__NtDuplicateObject(PPCContext&, uint8_t*);
void __imp__XamVoiceIsActiveProcess(PPCContext&, uint8_t*);
void __imp__XamVoiceHeadsetPresent(PPCContext&, uint8_t*);
void __imp__XamVoiceCreate(PPCContext&, uint8_t*);
void __imp__XamVoiceClose(PPCContext&, uint8_t*);
void __imp__ExRegisterTitleTerminateNotification(PPCContext&, uint8_t*);
void __imp__KeSetEvent(PPCContext&, uint8_t*);
void __imp__KeResetEvent(PPCContext&, uint8_t*);
void __imp__KeWaitForMultipleObjects(PPCContext&, uint8_t*);
void __imp__XAudioGetSpeakerConfig(PPCContext&, uint8_t*);
void __imp__XAudioRegisterRenderDriverClient(PPCContext&, uint8_t*);
void __imp__XAudioUnregisterRenderDriverClient(PPCContext&, uint8_t*);
void __imp__XAudioSubmitRenderDriverFrame(PPCContext&, uint8_t*);
void __imp__XMACreateContext(PPCContext&, uint8_t*);
void __imp__XMAReleaseContext(PPCContext&, uint8_t*);
void __imp__MmMapIoSpace(PPCContext&, uint8_t*);
void __imp__XAudioGetVoiceCategoryVolume(PPCContext&, uint8_t*);
void __imp__XamNotifyCreateListener(PPCContext&, uint8_t*);
void __imp__XNotifyGetNext(PPCContext&, uint8_t*);
void __imp__XamGetSystemVersion(PPCContext&, uint8_t*);
void __imp__NetDll_XNetStartup(PPCContext&, uint8_t*);
void __imp__NetDll_XNetCleanup(PPCContext&, uint8_t*);
void __imp__NetDll_WSAStartup(PPCContext&, uint8_t*);
void __imp__NetDll_WSACleanup(PPCContext&, uint8_t*);
void __imp__NetDll_WSAGetLastError(PPCContext&, uint8_t*);
void __imp__NetDll_XNetGetEthernetLinkStatus(PPCContext&, uint8_t*);
void __imp__XNetLogonGetTitleID(PPCContext&, uint8_t*);
void __imp__XNetLogonGetMachineID(PPCContext&, uint8_t*);
void __imp__XamUserGetXUID(PPCContext&, uint8_t*);
void __imp__XamUserGetSigninState(PPCContext&, uint8_t*);
void __imp__XamUserGetSigninInfo(PPCContext&, uint8_t*);
void __imp__XamUserGetName(PPCContext&, uint8_t*);
void __imp__XamUserCheckPrivilege(PPCContext&, uint8_t*);
void __imp__XamUserAreUsersFriends(PPCContext&, uint8_t*);
void __imp__XamUserGetDeviceContext(PPCContext&, uint8_t*);
void __imp__XamUserReadProfileSettings(PPCContext&, uint8_t*);
void __imp__XamUserWriteProfileSettings(PPCContext&, uint8_t*);
void __imp__ObLookupThreadByThreadId(PPCContext&, uint8_t*);
void __imp__ObOpenObjectByPointer(PPCContext&, uint8_t*);
void __imp__KeQueryBasePriorityThread(PPCContext&, uint8_t*);
void __imp__KfAcquireSpinLock(PPCContext&, uint8_t*);
void __imp__KfReleaseSpinLock(PPCContext&, uint8_t*);
void __imp__KeAcquireSpinLockAtRaisedIrql(PPCContext&, uint8_t*);
void __imp__KeReleaseSpinLockFromRaisedIrql(PPCContext&, uint8_t*);
void __imp__RtlTryEnterCriticalSection(PPCContext&, uint8_t*);
void __imp__RtlFillMemoryUlong(PPCContext&, uint8_t*);
void __imp__RtlCompareMemoryUlong(PPCContext&, uint8_t*);
void __imp__XamShowDeviceSelectorUI(PPCContext&, uint8_t*);
void __imp__XamContentGetDeviceState(PPCContext&, uint8_t*);
void __imp__XamContentGetDeviceData(PPCContext&, uint8_t*);
void __imp__XamContentCreateEx(PPCContext&, uint8_t*);
void __imp__XamContentClose(PPCContext&, uint8_t*);
void __imp__XamContentFlush(PPCContext&, uint8_t*);
void __imp__XamContentDelete(PPCContext&, uint8_t*);
void __imp__XamContentGetCreator(PPCContext&, uint8_t*);
void __imp__XamContentCreateEnumerator(PPCContext&, uint8_t*);
void __imp__XamEnumerate(PPCContext&, uint8_t*);
void __imp__NtWriteFile(PPCContext&, uint8_t*);
void __imp__NtFlushBuffersFile(PPCContext&, uint8_t*);
void __imp__KeInitializeDpc(PPCContext&, uint8_t*);
void __imp__KeInsertQueueDpc(PPCContext&, uint8_t*);
void __imp__XeCryptSha256Init(PPCContext&, uint8_t*);
void __imp__XeCryptSha256Update(PPCContext&, uint8_t*);
void __imp__XeCryptSha256Final(PPCContext&, uint8_t*);
void __imp__XamUserCreateAchievementEnumerator(PPCContext&, uint8_t*);
void __imp__KiApcNormalRoutineNop(PPCContext&, uint8_t*);
void __imp__VdCallGraphicsNotificationRoutines(PPCContext&, uint8_t*);
void __imp__VdEnableDisableClockGating(PPCContext&, uint8_t*);
void __imp__VdEnableRingBufferRPtrWriteBack(PPCContext&, uint8_t*);
void __imp__VdGetCurrentDisplayGamma(PPCContext&, uint8_t*);
void __imp__VdGetCurrentDisplayInformation(PPCContext&, uint8_t*);
void __imp__VdGetSystemCommandBuffer(PPCContext&, uint8_t*);
void __imp__VdInitializeEngines(PPCContext&, uint8_t*);
void __imp__VdInitializeRingBuffer(PPCContext&, uint8_t*);
void __imp__VdInitializeScalerCommandBuffer(PPCContext&, uint8_t*);
void __imp__VdIsHSIOTrainingSucceeded(PPCContext&, uint8_t*);
void __imp__VdPersistDisplay(PPCContext&, uint8_t*);
void __imp__VdQueryVideoFlags(PPCContext&, uint8_t*);
void __imp__VdQueryVideoMode(PPCContext&, uint8_t*);
void __imp__VdSetDisplayMode(PPCContext&, uint8_t*);
void __imp__VdSetDisplayModeOverride(PPCContext&, uint8_t*);
void __imp__VdSetGraphicsInterruptCallback(PPCContext&, uint8_t*);
void __imp__VdSetSystemCommandBufferGpuIdentifierAddress(PPCContext&, uint8_t*);
void __imp__VdShutdownEngines(PPCContext&, uint8_t*);
void __imp__VdSwap(PPCContext&, uint8_t*);
void __imp__VdRetrainEDRAM(PPCContext&, uint8_t*);
void __imp__VdRetrainEDRAMWorker(PPCContext&, uint8_t*);
}
namespace ufc3::nx {
const NativeImportBinding kNativeImports[] = {
    {"xboxkrnl", "ExCreateThread", 13, 0x8324C404, &__imp__ExCreateThread},
    {"xboxkrnl", "ExTerminateThread", 25, 0x8324C214, &__imp__ExTerminateThread},
    {"xboxkrnl", "NtResumeThread", 245, 0x8324C224, &__imp__NtResumeThread},
    {"xboxkrnl", "KeTlsAlloc", 338, 0x8324C7D4, &__imp__KeTlsAlloc},
    {"xboxkrnl", "KeTlsFree", 339, 0x8324C7F4, &__imp__KeTlsFree},
    {"xboxkrnl", "KeTlsGetValue", 340, 0x8324C7C4, &__imp__KeTlsGetValue},
    {"xboxkrnl", "KeTlsSetValue", 341, 0x8324C7E4, &__imp__KeTlsSetValue},
    {"xboxkrnl", "NtCreateEvent", 209, 0x8324C1C4, &__imp__NtCreateEvent},
    {"xboxkrnl", "NtSetEvent", 246, 0x8324C1A4, &__imp__NtSetEvent},
    {"xboxkrnl", "NtClearEvent", 206, 0x8324C1B4, &__imp__NtClearEvent},
    {"xboxkrnl", "NtWaitForSingleObjectEx", 253, 0x8324C194, &__imp__NtWaitForSingleObjectEx},
    {"xboxkrnl", "NtClose", 207, 0x8324C304, &__imp__NtClose},
    {"xboxkrnl", "NtAllocateVirtualMemory", 204, 0x8324C284, &__imp__NtAllocateVirtualMemory},
    {"xboxkrnl", "NtFreeVirtualMemory", 220, 0x8324C2B4, &__imp__NtFreeVirtualMemory},
    {"xboxkrnl", "NtQueryVirtualMemory", 238, 0x8324C2D4, &__imp__NtQueryVirtualMemory},
    {"xboxkrnl", "RtlInitializeCriticalSection", 302, 0x8324BEB4, &__imp__RtlInitializeCriticalSection},
    {"xboxkrnl", "RtlEnterCriticalSection", 293, 0x8324BDA4, &__imp__RtlEnterCriticalSection},
    {"xboxkrnl", "RtlLeaveCriticalSection", 304, 0x8324BDB4, &__imp__RtlLeaveCriticalSection},
    {"xam", "XGetLanguage", 973, 0x8324BD64, &__imp__XGetLanguage},
    {"xam", "XamGetExecutionId", 640, 0x8324BD94, &__imp__XamGetExecutionId},
    {"xboxkrnl", "NtCreateFile", 210, 0x8324C1F4, &__imp__NtCreateFile},
    {"xboxkrnl", "NtOpenFile", 223, 0x8324C1E4, &__imp__NtOpenFile},
    {"xboxkrnl", "NtReadFile", 240, 0x8324C3B4, &__imp__NtReadFile},
    {"xboxkrnl", "NtQueryInformationFile", 232, 0x8324C364, &__imp__NtQueryInformationFile},
    {"xboxkrnl", "NtSetInformationFile", 247, 0x8324C314, &__imp__NtSetInformationFile},
    {"xboxkrnl", "NtQueryFullAttributesFile", 231, 0x8324C384, &__imp__NtQueryFullAttributesFile},
    {"xboxkrnl", "NtQueryDirectoryFile", 228, 0x8324C394, &__imp__NtQueryDirectoryFile},
    {"xboxkrnl", "DbgPrint", 3, 0x8324BFC4, &__imp__DbgPrint},
    {"xboxkrnl", "ExGetXConfigSetting", 16, 0x8324C004, &__imp__ExGetXConfigSetting},
    {"xam", "XGetAVPack", 971, 0x8324BD74, &__imp__XGetAVPack},
    {"xboxkrnl", "XexCheckExecutablePrivilege", 404, 0x8324C1D4, &__imp__XexCheckExecutablePrivilege},
    {"xboxkrnl", "KeGetCurrentProcessType", 102, 0x8324BDE4, &__imp__KeGetCurrentProcessType},
    {"xboxkrnl", "RtlImageXexHeaderField", 299, 0x8324C424, &__imp__RtlImageXexHeaderField},
    {"xboxkrnl", "RtlInitializeCriticalSectionAndSpinCount", 303, 0x8324BDC4, &__imp__RtlInitializeCriticalSectionAndSpinCount},
    {"xboxkrnl", "KeQuerySystemTime", 132, 0x8324C344, &__imp__KeQuerySystemTime},
    {"xboxkrnl", "KeQueryPerformanceFrequency", 131, 0x8324BEC4, &__imp__KeQueryPerformanceFrequency},
    {"xboxkrnl", "XexLoadImage", 409, 0x8324C3F4, &__imp__XexLoadImage},
    {"xboxkrnl", "XexGetModuleHandle", 405, 0x8324C7B4, &__imp__XexGetModuleHandle},
    {"xboxkrnl", "XexGetProcedureAddress", 407, 0x8324C3E4, &__imp__XexGetProcedureAddress},
    {"xboxkrnl", "XexUnloadImage", 417, 0x8324C3D4, &__imp__XexUnloadImage},
    {"xboxkrnl", "RtlNtStatusToDosError", 309, 0x8324C164, &__imp__RtlNtStatusToDosError},
    {"xboxkrnl", "RtlTimeToTimeFields", 320, 0x8324C334, &__imp__RtlTimeToTimeFields},
    {"xboxkrnl", "RtlTimeFieldsToTime", 319, 0x8324C9F4, &__imp__RtlTimeFieldsToTime},
    {"xam", "XMsgInProcessCall", 500, 0x8324C574, &__imp__XMsgInProcessCall},
    {"xam", "XamContentGetLicenseMask", 614, 0x8324BCC4, &__imp__XamContentGetLicenseMask},
    {"xam", "XMsgStartIORequest", 503, 0x8324BBC4, &__imp__XMsgStartIORequest},
    {"xam", "XMsgStartIORequestEx", 508, 0x8324C724, &__imp__XMsgStartIORequestEx},
    {"xboxkrnl", "RtlInitAnsiString", 300, 0x8324C144, &__imp__RtlInitAnsiString},
    {"xboxkrnl", "RtlInitUnicodeString", 301, 0x8324C8A4, &__imp__RtlInitUnicodeString},
    {"xboxkrnl", "RtlMultiByteToUnicodeN", 307, 0x8324C174, &__imp__RtlMultiByteToUnicodeN},
    {"xboxkrnl", "RtlUnicodeToMultiByteN", 323, 0x8324C184, &__imp__RtlUnicodeToMultiByteN},
    {"xboxkrnl", "MmAllocatePhysicalMemoryEx", 186, 0x8324C114, &__imp__MmAllocatePhysicalMemoryEx},
    {"xboxkrnl", "MmFreePhysicalMemory", 189, 0x8324BED4, &__imp__MmFreePhysicalMemory},
    {"xboxkrnl", "MmGetPhysicalAddress", 190, 0x8324BE64, &__imp__MmGetPhysicalAddress},
    {"xboxkrnl", "MmQueryAllocationSize", 197, 0x8324C2F4, &__imp__MmQueryAllocationSize},
    {"xboxkrnl", "MmQueryAddressProtect", 196, 0x8324BE94, &__imp__MmQueryAddressProtect},
    {"xboxkrnl", "FscSetCacheElementCount", 33, 0x8324C324, &__imp__FscSetCacheElementCount},
    {"xam", "XGetVideoMode", 977, 0x8324BB54, &__imp__XGetVideoMode},
    {"xam", "XGetGameRegion", 972, 0x8324C7A4, &__imp__XGetGameRegion},
    {"xboxkrnl", "KeDelayExecutionThread", 90, 0x8324C374, &__imp__KeDelayExecutionThread},
    {"xboxkrnl", "NtCreateSemaphore", 213, 0x8324C844, &__imp__NtCreateSemaphore},
    {"xboxkrnl", "NtReleaseSemaphore", 243, 0x8324C854, &__imp__NtReleaseSemaphore},
    {"xboxkrnl", "ObReferenceObjectByHandle", 272, 0x8324BF94, &__imp__ObReferenceObjectByHandle},
    {"xboxkrnl", "ObDereferenceObject", 261, 0x8324BF74, &__imp__ObDereferenceObject},
    {"xboxkrnl", "KeSetAffinityThread", 151, 0x8324C274, &__imp__KeSetAffinityThread},
    {"xboxkrnl", "KeSetBasePriorityThread", 153, 0x8324BF84, &__imp__KeSetBasePriorityThread},
    {"xboxkrnl", "KeWaitForSingleObject", 176, 0x8324BF54, &__imp__KeWaitForSingleObject},
    {"xam", "XamInputGetCapabilities", 400, 0x8324BD14, &__imp__XamInputGetCapabilities},
    {"xam", "XamInputGetState", 401, 0x8324BD24, &__imp__XamInputGetState},
    {"xam", "XamInputSetState", 402, 0x8324BD34, &__imp__XamInputSetState},
    {"xam", "XamInputGetKeystrokeEx", 408, 0x8324BD44, &__imp__XamInputGetKeystrokeEx},
    {"xboxkrnl", "RtlRaiseException", 310, 0x8324C2E4, &__imp__RtlRaiseException},
    {"xboxkrnl", "NtWaitForMultipleObjectsEx", 254, 0x8324C864, &__imp__NtWaitForMultipleObjectsEx},
    {"xboxkrnl", "KeEnterCriticalRegion", 95, 0x8324C104, &__imp__KeEnterCriticalRegion},
    {"xboxkrnl", "KeLeaveCriticalRegion", 125, 0x8324C0D4, &__imp__KeLeaveCriticalRegion},
    {"xboxkrnl", "NtCreateMutant", 212, 0x8324CA14, &__imp__NtCreateMutant},
    {"xboxkrnl", "NtReleaseMutant", 242, 0x8324CA04, &__imp__NtReleaseMutant},
    {"xboxkrnl", "NtSuspendThread", 252, 0x8324C264, &__imp__NtSuspendThread},
    {"xboxkrnl", "NtCreateTimer", 215, 0x8324CC34, &__imp__NtCreateTimer},
    {"xboxkrnl", "NtSetTimerEx", 250, 0x8324CC24, &__imp__NtSetTimerEx},
    {"xboxkrnl", "NtCancelTimer", 205, 0x8324CC14, &__imp__NtCancelTimer},
    {"xboxkrnl", "NtDuplicateObject", 218, 0x8324C3C4, &__imp__NtDuplicateObject},
    {"xam", "XamVoiceIsActiveProcess", 1175, 0x8324CB14, &__imp__XamVoiceIsActiveProcess},
    {"xam", "XamVoiceHeadsetPresent", 781, 0x8324CB34, &__imp__XamVoiceHeadsetPresent},
    {"xam", "XamVoiceCreate", 780, 0x8324CB64, &__imp__XamVoiceCreate},
    {"xam", "XamVoiceClose", 783, 0x8324CB44, &__imp__XamVoiceClose},
    {"xboxkrnl", "ExRegisterTitleTerminateNotification", 21, 0x8324BFE4, &__imp__ExRegisterTitleTerminateNotification},
    {"xboxkrnl", "KeSetEvent", 157, 0x8324BF34, &__imp__KeSetEvent},
    {"xboxkrnl", "KeResetEvent", 143, 0x8324BF44, &__imp__KeResetEvent},
    {"xboxkrnl", "KeWaitForMultipleObjects", 175, 0x8324CBB4, &__imp__KeWaitForMultipleObjects},
    {"xboxkrnl", "XAudioGetSpeakerConfig", 511, 0x8324CBF4, &__imp__XAudioGetSpeakerConfig},
    {"xboxkrnl", "XAudioRegisterRenderDriverClient", 499, 0x8324CBE4, &__imp__XAudioRegisterRenderDriverClient},
    {"xboxkrnl", "XAudioUnregisterRenderDriverClient", 500, 0x8324CBD4, &__imp__XAudioUnregisterRenderDriverClient},
    {"xboxkrnl", "XAudioSubmitRenderDriverFrame", 501, 0x8324CBC4, &__imp__XAudioSubmitRenderDriverFrame},
    {"xboxkrnl", "XMACreateContext", 548, 0x8324CB94, &__imp__XMACreateContext},
    {"xboxkrnl", "XMAReleaseContext", 550, 0x8324CBA4, &__imp__XMAReleaseContext},
    {"xboxkrnl", "MmMapIoSpace", 194, 0x8324CB84, &__imp__MmMapIoSpace},
    {"xboxkrnl", "XAudioGetVoiceCategoryVolume", 504, 0x8324CB74, &__imp__XAudioGetVoiceCategoryVolume},
    {"xam", "XamNotifyCreateListener", 650, 0x8324BC54, &__imp__XamNotifyCreateListener},
    {"xam", "XNotifyGetNext", 651, 0x8324BB44, &__imp__XNotifyGetNext},
    {"xam", "XamGetSystemVersion", 642, 0x8324BC14, &__imp__XamGetSystemVersion},
    {"xam", "NetDll_XNetStartup", 51, 0x8324C444, &__imp__NetDll_XNetStartup},
    {"xam", "NetDll_XNetCleanup", 52, 0x8324C454, &__imp__NetDll_XNetCleanup},
    {"xam", "NetDll_WSAStartup", 1, 0x8324C5F4, &__imp__NetDll_WSAStartup},
    {"xam", "NetDll_WSACleanup", 2, 0x8324C604, &__imp__NetDll_WSACleanup},
    {"xam", "NetDll_WSAGetLastError", 27, 0x8324C704, &__imp__NetDll_WSAGetLastError},
    {"xam", "NetDll_XNetGetEthernetLinkStatus", 75, 0x8324C534, &__imp__NetDll_XNetGetEthernetLinkStatus},
    {"xam", "XNetLogonGetTitleID", 310, 0x8324C5A4, &__imp__XNetLogonGetTitleID},
    {"xam", "XNetLogonGetMachineID", 309, 0x8324C594, &__imp__XNetLogonGetMachineID},
    {"xam", "XamUserGetXUID", 522, 0x8324BC44, &__imp__XamUserGetXUID},
    {"xam", "XamUserGetSigninState", 528, 0x8324BBE4, &__imp__XamUserGetSigninState},
    {"xam", "XamUserGetSigninInfo", 551, 0x8324BC64, &__imp__XamUserGetSigninInfo},
    {"xam", "XamUserGetName", 526, 0x8324BBD4, &__imp__XamUserGetName},
    {"xam", "XamUserCheckPrivilege", 530, 0x8324BC04, &__imp__XamUserCheckPrivilege},
    {"xam", "XamUserAreUsersFriends", 531, 0x8324BBF4, &__imp__XamUserAreUsersFriends},
    {"xam", "XamUserGetDeviceContext", 520, 0x8324CB24, &__imp__XamUserGetDeviceContext},
    {"xam", "XamUserReadProfileSettings", 537, 0x8324C544, &__imp__XamUserReadProfileSettings},
    {"xam", "XamUserWriteProfileSettings", 538, 0x8324C554, &__imp__XamUserWriteProfileSettings},
    {"xboxkrnl", "ObLookupThreadByThreadId", 267, 0x8324C244, &__imp__ObLookupThreadByThreadId},
    {"xboxkrnl", "ObOpenObjectByPointer", 270, 0x8324C234, &__imp__ObOpenObjectByPointer},
    {"xboxkrnl", "KeQueryBasePriorityThread", 129, 0x8324C254, &__imp__KeQueryBasePriorityThread},
    {"xboxkrnl", "KfAcquireSpinLock", 177, 0x8324BE24, &__imp__KfAcquireSpinLock},
    {"xboxkrnl", "KfReleaseSpinLock", 180, 0x8324BE14, &__imp__KfReleaseSpinLock},
    {"xboxkrnl", "KeAcquireSpinLockAtRaisedIrql", 77, 0x8324BE04, &__imp__KeAcquireSpinLockAtRaisedIrql},
    {"xboxkrnl", "KeReleaseSpinLockFromRaisedIrql", 137, 0x8324BDF4, &__imp__KeReleaseSpinLockFromRaisedIrql},
    {"xboxkrnl", "RtlTryEnterCriticalSection", 321, 0x8324BDD4, &__imp__RtlTryEnterCriticalSection},
    {"xboxkrnl", "RtlFillMemoryUlong", 294, 0x8324C0C4, &__imp__RtlFillMemoryUlong},
    {"xboxkrnl", "RtlCompareMemoryUlong", 283, 0x8324C2C4, &__imp__RtlCompareMemoryUlong},
    {"xam", "XamShowDeviceSelectorUI", 715, 0x8324BBA4, &__imp__XamShowDeviceSelectorUI},
    {"xam", "XamContentGetDeviceState", 613, 0x8324BCE4, &__imp__XamContentGetDeviceState},
    {"xam", "XamContentGetDeviceData", 606, 0x8324BCF4, &__imp__XamContentGetDeviceData},
    {"xam", "XamContentCreateEx", 601, 0x8324BC74, &__imp__XamContentCreateEx},
    {"xam", "XamContentClose", 602, 0x8324BC94, &__imp__XamContentClose},
    {"xam", "XamContentFlush", 615, 0x8324BCA4, &__imp__XamContentFlush},
    {"xam", "XamContentDelete", 603, 0x8324BC84, &__imp__XamContentDelete},
    {"xam", "XamContentGetCreator", 610, 0x8324BCB4, &__imp__XamContentGetCreator},
    {"xam", "XamContentCreateEnumerator", 604, 0x8324BCD4, &__imp__XamContentCreateEnumerator},
    {"xam", "XamEnumerate", 592, 0x8324BD04, &__imp__XamEnumerate},
    {"xboxkrnl", "NtWriteFile", 255, 0x8324C204, &__imp__NtWriteFile},
    {"xboxkrnl", "NtFlushBuffersFile", 219, 0x8324C9B4, &__imp__NtFlushBuffersFile},
    {"xboxkrnl", "KeInitializeDpc", 111, 0x8324BFA4, &__imp__KeInitializeDpc},
    {"xboxkrnl", "KeInsertQueueDpc", 123, 0x8324BF64, &__imp__KeInsertQueueDpc},
    {"xboxkrnl", "XeCryptSha256Init", 784, 0x8324C8E4, &__imp__XeCryptSha256Init},
    {"xboxkrnl", "XeCryptSha256Update", 785, 0x8324C8B4, &__imp__XeCryptSha256Update},
    {"xboxkrnl", "XeCryptSha256Final", 786, 0x8324C914, &__imp__XeCryptSha256Final},
    {"xam", "XamUserCreateAchievementEnumerator", 750, 0x8324BC34, &__imp__XamUserCreateAchievementEnumerator},
    {"xboxkrnl", "KiApcNormalRoutineNop", 479, 0x8324BE34, &__imp__KiApcNormalRoutineNop},
    {"xboxkrnl", "VdCallGraphicsNotificationRoutines", 433, 0x8324C0A4, &__imp__VdCallGraphicsNotificationRoutines},
    {"xboxkrnl", "VdEnableDisableClockGating", 436, 0x8324BEA4, &__imp__VdEnableDisableClockGating},
    {"xboxkrnl", "VdEnableRingBufferRPtrWriteBack", 438, 0x8324BE44, &__imp__VdEnableRingBufferRPtrWriteBack},
    {"xboxkrnl", "VdGetCurrentDisplayGamma", 441, 0x8324C084, &__imp__VdGetCurrentDisplayGamma},
    {"xboxkrnl", "VdGetCurrentDisplayInformation", 442, 0x8324C024, &__imp__VdGetCurrentDisplayInformation},
    {"xboxkrnl", "VdGetSystemCommandBuffer", 445, 0x8324BF04, &__imp__VdGetSystemCommandBuffer},
    {"xboxkrnl", "VdInitializeEngines", 450, 0x8324C064, &__imp__VdInitializeEngines},
    {"xboxkrnl", "VdInitializeRingBuffer", 451, 0x8324BE54, &__imp__VdInitializeRingBuffer},
    {"xboxkrnl", "VdInitializeScalerCommandBuffer", 453, 0x8324C0B4, &__imp__VdInitializeScalerCommandBuffer},
    {"xboxkrnl", "VdIsHSIOTrainingSucceeded", 454, 0x8324C074, &__imp__VdIsHSIOTrainingSucceeded},
    {"xboxkrnl", "VdPersistDisplay", 455, 0x8324BEE4, &__imp__VdPersistDisplay},
    {"xboxkrnl", "VdQueryVideoFlags", 457, 0x8324C094, &__imp__VdQueryVideoFlags},
    {"xboxkrnl", "VdQueryVideoMode", 458, 0x8324C014, &__imp__VdQueryVideoMode},
    {"xboxkrnl", "VdSetDisplayMode", 467, 0x8324C034, &__imp__VdSetDisplayMode},
    {"xboxkrnl", "VdSetDisplayModeOverride", 468, 0x8324C044, &__imp__VdSetDisplayModeOverride},
    {"xboxkrnl", "VdSetGraphicsInterruptCallback", 469, 0x8324C054, &__imp__VdSetGraphicsInterruptCallback},
    {"xboxkrnl", "VdSetSystemCommandBufferGpuIdentifierAddress", 473, 0x8324BE74, &__imp__VdSetSystemCommandBufferGpuIdentifierAddress},
    {"xboxkrnl", "VdShutdownEngines", 476, 0x8324BFF4, &__imp__VdShutdownEngines},
    {"xboxkrnl", "VdSwap", 603, 0x8324BEF4, &__imp__VdSwap},
    {"xboxkrnl", "VdRetrainEDRAM", 617, 0x8324C0E4, &__imp__VdRetrainEDRAM},
    {"xboxkrnl", "VdRetrainEDRAMWorker", 618, 0x8324C0F4, &__imp__VdRetrainEDRAMWorker},
};
const unsigned kNativeImportCount = sizeof(kNativeImports) / sizeof(kNativeImports[0]);
}
