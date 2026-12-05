"""Generate explicit native bindings; never infer support from symbol presence."""
import json
import argparse
import struct
from pathlib import Path

root = Path(__file__).resolve().parent
parser = argparse.ArgumentParser()
parser.add_argument('--files', action='store_true')
parser.add_argument('--startup', action='store_true')
args = parser.parse_args()
names = '''ExCreateThread ExTerminateThread NtResumeThread KeTlsAlloc KeTlsFree KeTlsGetValue
KeTlsSetValue NtCreateEvent NtSetEvent NtClearEvent NtWaitForSingleObjectEx NtClose
NtAllocateVirtualMemory NtFreeVirtualMemory NtQueryVirtualMemory
RtlInitializeCriticalSection RtlEnterCriticalSection RtlLeaveCriticalSection
XGetLanguage XamGetExecutionId'''.split()
if args.files:
    names += '''NtCreateFile NtOpenFile NtReadFile NtQueryInformationFile
NtSetInformationFile NtQueryFullAttributesFile NtQueryDirectoryFile'''.split()
if args.startup:
    names += '''DbgPrint ExGetXConfigSetting XGetAVPack XexCheckExecutablePrivilege
KeGetCurrentProcessType RtlImageXexHeaderField RtlInitializeCriticalSectionAndSpinCount'''.split()
    names += '''KeQuerySystemTime KeQueryPerformanceFrequency'''.split()
    names += '''XexLoadImage XexGetModuleHandle XexGetProcedureAddress XexUnloadImage'''.split()
    names += ['RtlNtStatusToDosError', 'RtlTimeToTimeFields', 'RtlTimeFieldsToTime']
    names += ['XMsgInProcessCall']
    names += ['XamContentGetLicenseMask', 'XMsgStartIORequest', 'XMsgStartIORequestEx']
    names += ['RtlInitAnsiString', 'RtlInitUnicodeString', 'RtlMultiByteToUnicodeN', 'RtlUnicodeToMultiByteN']
    names += ['MmAllocatePhysicalMemoryEx', 'MmFreePhysicalMemory', 'MmGetPhysicalAddress',
              'MmQueryAllocationSize', 'MmQueryAddressProtect']
    names += ['FscSetCacheElementCount', 'XGetVideoMode', 'XGetGameRegion',
              'KeDelayExecutionThread', 'NtCreateSemaphore', 'NtReleaseSemaphore']
    names += ['ObReferenceObjectByHandle', 'ObDereferenceObject', 'KeSetAffinityThread',
              'KeSetBasePriorityThread', 'KeWaitForSingleObject']
    names += ['XamInputGetCapabilities', 'XamInputGetState', 'XamInputSetState',
              'XamInputGetKeystrokeEx', 'RtlRaiseException']
    names += ['NtWaitForMultipleObjectsEx', 'KeEnterCriticalRegion', 'KeLeaveCriticalRegion','NtCreateMutant','NtReleaseMutant','NtSuspendThread']
    names += ['NtCreateTimer','NtSetTimerEx','NtCancelTimer']
    names += ['NtDuplicateObject']
    names += ['XamVoiceIsActiveProcess','XamVoiceHeadsetPresent','XamVoiceCreate','XamVoiceClose']
    names += ['ExRegisterTitleTerminateNotification', 'KeSetEvent', 'KeResetEvent']
    names += ['KeWaitForMultipleObjects', 'XAudioGetSpeakerConfig']
    names += ['XAudioRegisterRenderDriverClient', 'XAudioUnregisterRenderDriverClient',
              'XAudioSubmitRenderDriverFrame', 'XMACreateContext', 'XMAReleaseContext', 'MmMapIoSpace']
    names += ['XAudioGetVoiceCategoryVolume']
    names += ['XamNotifyCreateListener', 'XNotifyGetNext']
    # Audited SDK compatibility query: legacy version 0 chooses the title's
    # ordinary XNetStartup path. It does not claim any newer dashboard exports.
    names += ['XamGetSystemVersion']
    names += ['NetDll_XNetStartup', 'NetDll_XNetCleanup', 'NetDll_WSAStartup',
              'NetDll_WSACleanup', 'NetDll_WSAGetLastError']
    names += ['NetDll_XNetGetEthernetLinkStatus']
    names += ['XNetLogonGetTitleID','XNetLogonGetMachineID']
    names += ['XamUserGetXUID', 'XamUserGetSigninState', 'XamUserGetSigninInfo',
              'XamUserGetName', 'XamUserCheckPrivilege', 'XamUserAreUsersFriends',
              'XamUserGetDeviceContext', 'XamUserReadProfileSettings', 'XamUserWriteProfileSettings']
    names += ['ObLookupThreadByThreadId', 'ObOpenObjectByPointer', 'KeQueryBasePriorityThread']
    names += ['KfAcquireSpinLock', 'KfReleaseSpinLock',
              'KeAcquireSpinLockAtRaisedIrql', 'KeReleaseSpinLockFromRaisedIrql']
    names += ['RtlTryEnterCriticalSection', 'RtlFillMemoryUlong', 'RtlCompareMemoryUlong']
    names += ['XamShowDeviceSelectorUI','XamContentGetDeviceState','XamContentGetDeviceData',
              'XamContentCreateEx','XamContentClose','XamContentFlush','XamContentDelete',
              'XamContentGetCreator','XamContentCreateEnumerator','XamEnumerate',
              'NtWriteFile','NtFlushBuffersFile']
    names += ['KeInitializeDpc', 'KeInsertQueueDpc']
    names += ['XeCryptSha256Init', 'XeCryptSha256Update', 'XeCryptSha256Final']
    names += ['XamUserCreateAchievementEnumerator']
    names += ['KiApcNormalRoutineNop']  # ordinal 479: checked title ME_INIT compatibility adapter
    names += '''VdCallGraphicsNotificationRoutines VdEnableDisableClockGating
VdEnableRingBufferRPtrWriteBack VdGetCurrentDisplayGamma VdGetCurrentDisplayInformation
VdGetSystemCommandBuffer VdInitializeEngines VdInitializeRingBuffer VdInitializeScalerCommandBuffer
VdIsHSIOTrainingSucceeded VdPersistDisplay VdQueryVideoFlags VdQueryVideoMode VdSetDisplayMode
VdSetDisplayModeOverride VdSetGraphicsInterruptCallback VdSetSystemCommandBufferGpuIdentifierAddress
VdShutdownEngines VdSwap VdRetrainEDRAM VdRetrainEDRAMWorker'''.split()
deps = json.loads((root / 'reports/title-import-dependencies.json').read_text(encoding='utf-8'))['imports']
by_name = {row['name']: row for row in deps}
selected = [by_name[name] for name in names]
# These two SDK STUBs have explicit local providers with independently checked
# semantics. Keep the original dependency classification visible in the report.
local_providers = {name:'game/ports/switch/network_logon.inc'
                   for name in ['XNetLogonGetTitleID','XNetLogonGetMachineID']}
for index,row in enumerate(selected):
    assert row['type'] == 'kFunction'
    if row['name'] in local_providers:
        provider = local_providers[row['name']]
        assert 'REX_EXPORT(__imp__'+row['name']+',' in (root/provider).read_text(encoding='utf-8')
        selected[index] = dict(row, local_native_provider=provider)
    else:
        assert row['sdk_source_candidates'] and not row['sdk_stub_declarations'],row['name']
image = (root / 'game/local-image/ufc3-image.bin').read_bytes()
variables = sorted((row for row in deps if row['type'] == 'kVariable'), key=lambda row: row['value_address'])
header = '''// Generated from explicit supported-call selection and verified local XEX metadata.
#pragma once
#include <rex/ppc/func.h>
#include <cstdint>
namespace ufc3::nx {
struct NativeImportBinding { const char* library; const char* name; uint16_t ordinal; uint32_t thunk; PPCFunc* function; };
struct VariableImportReference { const char* name; uint16_t ordinal; uint32_t address; uint32_t original; };
extern const NativeImportBinding kNativeImports[];
extern const unsigned kNativeImportCount;
inline constexpr VariableImportReference kVariableImports[] = {
'''
for row in variables:
    value = struct.unpack_from('>I', image, row['value_address']-0x82000000)[0]
    header += f'    {{"{row["name"]}", {row["ordinal"]}, 0x{row["value_address"]:X}, 0x{value:X}}},\n'
header += '};\n}\n'
cpp = '#include "native_import_bindings.h"\nextern "C" {\n'
cpp += ''.join(f'void __imp__{row["name"]}(PPCContext&, uint8_t*);\n' for row in selected)
cpp += '}\nnamespace ufc3::nx {\nconst NativeImportBinding kNativeImports[] = {\n'
for row in selected:
    cpp += f'    {{"{row["library"].split(".")[0]}", "{row["name"]}", {row["ordinal"]}, 0x{row["thunk_address"]:X}, &__imp__{row["name"]}}},\n'
cpp += '};\nconst unsigned kNativeImportCount = sizeof(kNativeImports) / sizeof(kNativeImports[0]);\n}\n'
(root / 'sdk-overlay-src/native_import_bindings.h').write_text(header, encoding='utf-8')
(root / 'sdk-overlay-src/native_import_bindings.cpp').write_text(cpp, encoding='utf-8')
(root / 'reports/native-import-selection.json').write_text(json.dumps({
    'functions': selected, 'function_count': len(selected), 'variable_count': len(variables),
    'all_title_imports_bound': False, 'game_entrypoint_executed': False,
    'limitations': 'Explicit initial selection; unsupported and SDK STUB exports are not bound. Hardware validation is pending.'
}, indent=2), encoding='utf-8')
print(f'Explicit native import selection: {len(selected)} functions, {len(variables)} variable records')
if args.startup:
    # Every unresolved title API has a stopping implementation, never a fake
    # success. Strong SDK definitions override these weak fallbacks and are
    # protected by the hook overlay's identical selection gate.
    required = json.loads((root / 'reports/guest-kernel-dependencies.json').read_text(encoding='utf-8'))['imports']
    cpp = '#include "startup_gate.h"\n#include <rex/ppc/context.h>\n'
    for row in required:
        name = '__imp__' + row['name']
        cpp += f'extern "C" __attribute__((weak)) void {name}(PPCContext& ctx, uint8_t*) {{ ufc3::nx::UnsupportedGuestImport("{name}", ctx); }}\n'
    (root / 'sdk-overlay-src/startup_import_traps.cpp').write_text(cpp, encoding='utf-8')
