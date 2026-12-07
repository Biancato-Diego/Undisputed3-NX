"""Emit the next kernel-core NRO after a successful, isolated SDK core link."""
import hashlib
import argparse
import json
import os
import struct
import subprocess
import sys
from pathlib import Path
from runtime_build_inputs import STARTUP_BASELINE_REPLACEMENTS

root = Path(__file__).resolve().parent
parser = argparse.ArgumentParser()
parser.add_argument('--guest-threads', action='store_true')
parser.add_argument('--title-module', action='store_true')
parser.add_argument('--kernel-imports', action='store_true')
parser.add_argument('--file-imports', action='store_true')
parser.add_argument('--startup-probe', action='store_true')
args = parser.parse_args()
if args.startup_probe: args.file_imports = True
if args.file_imports: args.kernel_imports = True
if args.kernel_imports: args.title_module = True
if args.title_module: args.guest_threads = True
version = '0.8.0' if args.title_module else '0.7.0' if args.guest_threads else '0.6.0'
stage = 'title-module' if args.title_module else 'guest-threads' if args.guest_threads else 'kernel-core'
title_expected = 'UFC3 - Title Module' if args.title_module else 'UFC3 - Guest Threads' if args.guest_threads else 'UFC3 - Kernel Core'
if args.kernel_imports: version, stage, title_expected = '0.9.0', 'kernel-imports', 'UFC3 - Kernel Imports'
if args.file_imports: version, stage, title_expected = '0.10.0', 'file-imports', 'UFC3 - File Imports'
if args.startup_probe: version, stage, title_expected = '0.150.0', 'startup-probe', 'UFC3 - Startup 0.150'
dk = Path('C:/devkitPro')
env = os.environ.copy()
env['DEVKITPRO'] = dk.as_posix()
subprocess.run([sys.executable, str(root / 'build_runtime.py'), '--kernel-core', '--kernel-link-probe'] +
               (['--startup-probe'] if args.startup_probe else ['--file-imports'] if args.file_imports else ['--kernel-imports'] if args.kernel_imports else ['--title-module'] if args.title_module else ['--guest-threads'] if args.guest_threads else []), check=True)
core = json.loads((root / 'reports/kernel-core-build.json').read_text(encoding='utf-8'))
if not core.get('kernel_probe_linked'): raise SystemExit('Kernel core still has unresolved dependencies; no NRO emitted')
out = root / 'build/kernel-core'
elf = out / 'kernel-probe.elf'
data = elf.read_bytes()
if data[:6] != b'\x7fELF\x02\x01' or struct.unpack_from('<HH', data, 16) != (3, 183):
    raise SystemExit('Kernel executable is not a PIE AArch64 ELF')
symbols = subprocess.check_output([str(dk / 'devkitA64/bin/aarch64-none-elf-nm.exe'), '-C', '--defined-only', str(elf)], text=True)
required = ['rex::Runtime::Setup(', 'rex::Runtime::Shutdown()', 'rex::system::KernelState::KernelState(',
            'rex::system::XEvent::Initialize(', 'rex::system::XSemaphore::Initialize(',
            'rex::system::util::ObjectTable::RemoveHandle(', '__libnx_exception_entry',
            'ufc3::nx::AbsoluteHostPath(']
if args.guest_threads:
    required = ['rex::Runtime::Setup(', 'rex::Runtime::Shutdown()', 'rex::system::KernelState::KernelState(',
                'rex::system::XThread::Create()', 'rex::system::XThread::Exit(',
                '__imp__ExCreateThread', '__imp__NtResumeThread', '__imp__ExTerminateThread',
                '__imp__KeTlsAlloc', '__imp__KeTlsFree', '__imp__KeTlsGetValue', '__imp__KeTlsSetValue',
                '__imp__sub_82B4E130', '__imp__sub_82B4CB68', '__libnx_exception_entry',
                'ufc3::nx::LoadOriginalXexImage(']
if args.title_module:
    required.remove('ufc3::nx::LoadOriginalXexImage(')
    required += ['rex::runtime::XexModule::Load(', 'rex::runtime::XexModule::LoadContinue()',
                 'rex::system::UserModule::LoadFromFile(', 'rex::system::UserModule::LoadFromMemory(',
                 'rex::system::KernelState::SetExecutableModule(', 'rex::system::XHostThread::Execute()']
if args.kernel_imports:
    required += ['rex::kernel::xboxkrnl::XboxkrnlModule::XboxkrnlModule(', 'rex::kernel::xam::XamModule::XamModule(',
                 'ufc3::nx::BindTitleImports(', 'ufc3::nx::InvokeTitleImport(', 'rex::thread::ExchangeEventState(',
                 '__imp__NtClose', '__imp__NtCreateEvent', '__imp__NtAllocateVirtualMemory', '__imp__XamGetExecutionId']
if args.file_imports:
    required += ['rex::system::XFile::Read(', 'ufc3::nx::VerifyFileImports(', '__imp__NtCreateFile',
                 '__imp__NtOpenFile', '__imp__NtReadFile', '__imp__NtQueryInformationFile',
                 '__imp__NtSetInformationFile', '__imp__NtQueryFullAttributesFile', '__imp__NtQueryDirectoryFile']
if args.startup_probe:
    required += ['__imp__xstart', 'ufc3::nx::RequireSupportedGuestImport(', 'ufc3::nx::UnsupportedGuestImport(',
                 '__imp__DbgPrint', '__imp__ExGetXConfigSetting', '__imp__KeQuerySystemTime', '__imp__KeQueryPerformanceFrequency',
                 '__imp__sub_831820A8', 'rex::runtime::InvalidFunctionTrap(',
                 '__imp__XexLoadImage', '__imp__XexGetModuleHandle', '__imp__XexGetProcedureAddress', '__imp__XexUnloadImage',
                 '__imp__RtlNtStatusToDosError', '__imp__RtlTimeToTimeFields', '__imp__RtlTimeFieldsToTime', '__imp__XMsgInProcessCall', 'ufc3::nx::InitializeNativeFaultReport(',
                 '__imp__XamContentGetLicenseMask', '__imp__XMsgStartIORequest', '__imp__XMsgStartIORequestEx',
                 '__imp__RtlInitAnsiString', '__imp__RtlInitUnicodeString', '__imp__sub_823C90F8',
                 '__imp__MmAllocatePhysicalMemoryEx', '__imp__MmFreePhysicalMemory', '__imp__MmGetPhysicalAddress',
                 '__imp__MmQueryAllocationSize', '__imp__MmQueryAddressProtect', '__imp__sub_823C75B0',
                 '__imp__FscSetCacheElementCount', '__imp__sub_823C78D8', '__imp__XGetVideoMode',
                 '__imp__XGetGameRegion', '__imp__KeDelayExecutionThread', '__imp__NtCreateSemaphore',
                 '__imp__NtReleaseSemaphore',
                 '__imp__ObReferenceObjectByHandle', '__imp__ObDereferenceObject', '__imp__sub_823CC5B8',
                 '__imp__KeSetAffinityThread', '__imp__KeSetBasePriorityThread', '__imp__KeWaitForSingleObject',
                 '__imp__XamInputGetCapabilities', '__imp__XamInputGetState', '__imp__XamInputSetState',
                 '__imp__XamInputGetKeystrokeEx', '__imp__RtlRaiseException', '__imp__sub_827A7120',
                 '__imp__NtWaitForMultipleObjectsEx', '__imp__KeEnterCriticalRegion', '__imp__KeLeaveCriticalRegion',
                 '__imp__ExRegisterTitleTerminateNotification', '__imp__KeSetEvent', '__imp__KeResetEvent',
                 '__imp__KeWaitForMultipleObjects', '__imp__XAudioGetSpeakerConfig', '__imp__sub_8301E6E0',
                 '__imp__XAudioRegisterRenderDriverClient', '__imp__XAudioUnregisterRenderDriverClient',
                 '__imp__XAudioSubmitRenderDriverFrame', '__imp__XMACreateContext', '__imp__XMAReleaseContext',
                 '__imp__XAudioGetVoiceCategoryVolume', '__imp__sub_83008868',
                 '__imp__XamNotifyCreateListener', '__imp__XNotifyGetNext', '__imp__sub_823C36C8', '__imp__XamGetSystemVersion',
                 '__imp__NetDll_XNetStartup', '__imp__NetDll_XNetCleanup', '__imp__NetDll_WSAStartup',
                 '__imp__NetDll_WSACleanup', '__imp__NetDll_WSAGetLastError',
                 '__imp__sub_823CA9F8', '__imp__sub_823CEFB8', 'ufc3::nx::VerifySwitchNetworkLoopback(',
                 'socketInitialize', 'socketExit',
                 '__imp__XamUserGetXUID', '__imp__XamUserGetSigninState', '__imp__XamUserGetSigninInfo',
                 '__imp__XamUserGetName', '__imp__XamUserCheckPrivilege', '__imp__XamUserAreUsersFriends',
                 '__imp__XamUserGetDeviceContext', '__imp__XamUserReadProfileSettings', '__imp__XamUserWriteProfileSettings',
                 '__imp__sub_823C3678', '__imp__sub_823C36D0', '__imp__sub_823CC690',
                 'ufc3::nx::VerifyLocalProfileServices(',
                 '__imp__ObLookupThreadByThreadId', '__imp__ObOpenObjectByPointer', '__imp__KeQueryBasePriorityThread',
                 '__imp__sub_823C3BE8', '__imp__sub_823C3CD8',
                 '__imp__MmMapIoSpace', 'ufc3::nx::CreateSwitchAudioSystem(', 'rex::audio::XmaDecoder::Setup(',
                 'ufc3::nx::RecordBlockedGuestImport(',
                 'ufc3::nx::RecordGuestImportForFault(', 'ufc3::nx::RecordNativeTermination(',
                 '__wrap_svcExitProcess', '__wrap_abort', '__wrap_diagAbortWithResult', '__wrap_svcBreak']
for name in required:
    if not any(' T ' in line and name in line for line in symbols.splitlines()):
        raise SystemExit('Required kernel implementation missing: ' + name)
if args.startup_probe:
    subprocess.run([sys.executable, str(root / 'verify_startup_gates.py')], check=True)
    subprocess.run([sys.executable, str(root / 'verify_linked_memory.py')], check=True)
nacp = out / 'kernel-core.nacp'
subprocess.run([str(dk / 'tools/bin/nacptool.exe'), '--create', title_expected, 'UFC3 Switch port', version, str(nacp)], check=True)
dist = root / 'runtime-dist/switch/ufc3'
dist.mkdir(parents=True, exist_ok=True)
nro = dist / 'ufc3-runtime.nro'
subprocess.run([str(dk / 'tools/bin/elf2nro.exe'), str(elf), str(nro), '--nacp=' + str(nacp),
                '--icon=' + str(root / 'runtime/assets/ufc3-icon.jpg')], check=True)
data = nro.read_bytes()
if data[16:20] != b'NRO0': raise SystemExit('Invalid NRO signature')
image_size = struct.unpack_from('<I', data, 24)[0]
segments = {}
previous_end = 0
for name, offset in [('text', 32), ('rodata', 40), ('data', 48)]:
    start, size = struct.unpack_from('<II', data, offset)
    if start % 4096 or start < previous_end or start + size > image_size:
        raise SystemExit('Invalid kernel NRO segment')
    segments[name] = {'offset': start, 'size': size}
    previous_end = start + size
if data[image_size:image_size + 4] != b'ASET': raise SystemExit('Missing NRO assets')
offset, size = struct.unpack_from('<QQ', data, image_size + 24)
if size != 0x4000 or image_size + offset + size > len(data): raise SystemExit('Invalid NACP extent')
title = data[image_size + offset:][:512].split(b'\0')[0].decode('utf-8')
if title != title_expected: raise SystemExit('Incorrect application title')
baseline = json.loads((root / 'reports/runtime-compile-0.5.json').read_text(encoding='utf-8'))
baseline = [dict(row, input_kind='proven_0.5_object') for row in baseline if Path(row['source']).name != 'main.cpp']
if args.kernel_imports: baseline = [row for row in baseline if Path(row['source']).stem != 'threading_switch']
if args.file_imports: baseline = [row for row in baseline if Path(row['source']).stem not in ('host_path_file', 'filesystem_switch')]
if args.startup_probe: baseline = [row for row in baseline if Path(row['source']).stem not in STARTUP_BASELINE_REPLACEMENTS]
kernel = json.loads((root / 'reports/kernel-core-compile.json').read_text(encoding='utf-8'))
probe = {'source': 'runtime/startup_probe_main.cpp' if args.startup_probe else 'runtime/file_imports_main.cpp' if args.file_imports else 'runtime/kernel_imports_main.cpp' if args.kernel_imports else 'runtime/title_module_main.cpp' if args.title_module else 'runtime/guest_threads_main.cpp' if args.guest_threads else 'runtime/kernel_link_probe.cpp', 'returncode': 0,
         'object_bytes': (out / 'kernel_link_probe.o').stat().st_size}
rows = baseline + kernel + [probe]
if args.startup_probe:
    graphics = json.loads((root / 'reports/graphics-native-runtime.json').read_text())
    if graphics['result'] != 'COMPILE_PASS': raise SystemExit('Native graphics compilation failed')
    rows += graphics['units']
if any(row['returncode'] for row in rows): raise SystemExit('Failed compilation input')
compile_report = root / 'reports/kernel-runtime-compile.json'
compile_report.write_text(json.dumps(rows, indent=2), encoding='utf-8')
report = {
    'artifact': str(nro.relative_to(root)), 'version': version, 'build_stage': stage,
    'readme_source': 'runtime/LEIA-ME-' + version.removesuffix('.0') + '.txt',
    'bytes': len(data), 'sha256': hashlib.sha256(data).hexdigest(),
    'format_validation': 'passed', 'architecture': 'AArch64', 'title': title, 'segments': segments,
    'runtime_units': len(rows), 'compile_report': str(compile_report.relative_to(root)),
    'kernel_core_units': core['compiled_kernel_units'], 'kernel_archive_sha256': core['sha256'],
    'linked_implementations': required, 'baseline_runtime_version': '0.5.0',
    'kernel_state_integrated': True, 'real_sdk_memory_manager': True, 'real_sdk_vfs': True,
    'native_sdk_threads': True,
    'kernel_object_lifecycle_checks': ['XThread', 'ObjectTable', 'SystemProcessTLS'] if args.guest_threads else ['XEvent', 'XSemaphore', 'ObjectTable'],
    'builtin_kernel_modules_loaded': False, 'title_imports_bound': False,
    'hardware_seh_unwind_supported': False, 'child_fiber_switching_supported': False,
    'dynamic_library_loading_supported': False, 'raw_hdd_cache_devices_mounted': False,
    'loads_complete_xex_image': args.guest_threads, 'game_entrypoint_executed': False,
    'hardware_tested': False, 'boots_full_game': False,
}
if args.guest_threads:
    report.update(original_xthread_integrated=True, kernel_calls_via_ppc_abi=True,
                  thread_process_under_test='system', title_tls_configured=False,
                  cpp_guest_exit_unwind=True, hardware_stack_guards_supported=False,
                  game_functions_linked=['sub_82B4E130', 'sub_82B4CB68'])
if args.title_module:
    reference = json.loads((root / 'reports/title-module-reference.json').read_text(encoding='utf-8'))
    report.update(thread_process_under_test='title', title_tls_configured=True,
                  kernel_object_lifecycle_checks=['UserModule', 'XexModule', 'XThread', 'ObjectTable', 'TitleProcessTLS', 'KernelDispatch'],
                  original_user_module_integrated=True, original_xex_module_integrated=True,
                  original_kernel_dispatch_thread=True, supported_module_build='verified UFC3 default.xex only',
                  lzx_modules_supported=False, elf_modules_supported=False, delta_patches_supported=False,
                  title_import_inventory=[{'library': lib['name'], 'functions': lib['functions'],
                                           'variables': lib['variables']} for lib in reference['libraries']],
                  title_tls_slots=reference['tls_slots'], title_static_tls_bytes=reference['tls_raw_size'])
if args.kernel_imports:
    selection = json.loads((root / 'reports/native-import-selection.json').read_text(encoding='utf-8'))
    report.update(builtin_kernel_modules_loaded=True, kernel_module_services_complete=False,
                  title_import_functions_bound=selection['function_count'], title_import_variables_bound=selection['variable_count'],
                  title_imports_remaining=285-selection['function_count']-selection['variable_count'],
                  sdk_stub_exports_enabled=False, dynamic_lookup_requires_selected_implementation=True,
                  event_state_exchange_atomic=True)
if args.file_imports:
    report.update(original_xfile_integrated=True, file_imports_integrated=True,
                  verifies_full_xex_via_ntreadfile=True, physical_file_read_buffers=True,
                  guest_file_apc_delivery=True, true_background_file_io=False,
                  directory_async_notifications_supported=False,
                  file_information_classes_supported=['Position', 'NetworkOpen', 'Internal', 'Alignment'],
                  file_set_information_classes_supported=['Position', 'Completion'],
                  game_files_modified=False)
if args.startup_probe:
    import re
    mappings = set(re.findall(r'\{\s*0x[0-9A-Fa-f]+,\s*(\w+)\s*\}',
                             (root / 'game/generated/default/ufc3_init.cpp').read_text(encoding='utf-8')))
    # Register-save/restore helpers have original names as well as sub_* and
    # xstart. The generated table also contains 272 imported API mappings.
    game_names = {name for name in mappings if not name.startswith('__imp__')}
    strong = {line.split()[-1] for line in symbols.splitlines() if ' T ' in line}
    original_functions = {'__imp__' + name for name in game_names}
    missing = original_functions - strong
    if len(original_functions) != 65887 or missing:
        raise SystemExit(f'Original game link incomplete: {len(original_functions)} expected names, {len(missing)} missing strong bodies')
    if any('__imp__' + row['name'] not in strong for row in selection['functions']):
        raise SystemExit('A selected API resolved to a weak stopping fallback instead of its SDK implementation')
    callbacks = json.loads((root / 'reports/startup-callback-codegen.json').read_text(encoding='utf-8'))
    audio = json.loads((root / 'reports/audio-callback-codegen.json').read_text(encoding='utf-8'))
    font = json.loads((root / 'reports/font-callback-codegen.json').read_text(encoding='utf-8'))
    media = json.loads((root / 'reports/media-callback-codegen.json').read_text(encoding='utf-8'))
    scene = json.loads((root / 'reports/scene-callback-codegen.json').read_text(encoding='utf-8'))
    fight = json.loads((root / 'reports/fight-callback-codegen.json').read_text(encoding='utf-8'))
    virtual = json.loads((root / 'reports/virtual-callback-codegen.json').read_text(encoding='utf-8'))
    supplements = (callbacks, audio, font, media, scene, fight, virtual)
    for supplement in supplements:
        if supplement['changed_baseline_bodies'] or not supplement['ppc_abi_header_unchanged']:
            raise SystemExit('Callback recovery modified the proven PPC baseline')
        if any('__imp__' + row['name'] not in strong for row in supplement['callbacks']):
            raise SystemExit('Supplemental original callback missing from link')
    supplemental_count = sum(supplement['new_functions'] for supplement in supplements)
    report.update(attempts_game_entrypoint=True, full_original_ppc_functions_linked=len(original_functions) + supplemental_count,
                  function_table_mappings=len(mappings) + supplemental_count, original_register_helpers=236,
                  complete_original_function_table=True, unsupported_import_policy='log and exit process',
                  compiled_sdk_hooks_gated=True, synthetic_success_stubs=False,
                  cpu_optimization=core['cpu_optimization'], graphics_backend_integrated=True,
                  eof_clipped_before_fs_ipc=True, host_read_failures_reported_as_io_error=True,
                  startup_wall_time_limit_seconds=None, startup_ui_stall_timeout_seconds=180, contains_recompiled_game_code=True)
    report.update(homogeneous_host_protection_calls=True, protection_failure_rolls_back=True,
                  stack_reuse_regression_cycles=3, guest_commit_failures_logged=True,
                  prior_0_11_hardware_result='preflight PASS; main thread allocation failed before xstart')
    report.update(system_time_import_bound=True, performance_frequency_import_bound=True,
                  clock_import_ppc_canary_checks=True, timebase_uses_same_guest_clock=True,
                  prior_0_12_hardware_result='original startup executed; stopped at KeQuerySystemTime in two sessions')
    report.update(baseline_original_functions=len(original_functions), baseline_function_table_mappings=len(mappings),
                  supplemental_original_callbacks=callbacks['callbacks'], supplemental_callback_count=callbacks['new_functions'],
                  supplemental_callback_source_sha256=callbacks['source_sha256'],
                  crt_callback_slots_covered=callbacks['active_callback_slots'], crt_callback_coverage_checked_before_launch=True,
                  cpu_optimization='O2 original game and supplemental callbacks', unknown_indirect_target_logs_caller_context=True,
                  original_ppc_cpu_archive=core['cpu_archive'], original_ppc_cpu_archive_sha256=core['cpu_archive_sha256'],
                  no_unoptimized_generated_game_objects_linked=core['no_unoptimized_generated_game_objects_linked'],
                  prior_0_13_hardware_result='clock imports PASS; original startup reached unregistered CRT callback 831820A8')
    report.update(resident_kernel_module_image_calls=True, kernel_exports_by_name_supported=True,
                  dynamic_lookup_uses_same_export_allowlist=True, kernel_module_thunk_cache_serialized=True,
                  kernel_module_load_counts_balanced=True, new_guest_dll_loading_supported=False,
                  guest_module_unloading_supported=False,
                  prior_0_14_hardware_result='18 preflight PASS lines; original startup reached XexLoadImage for resident xam.xex')
    report.update(original_ntstatus_error_table_integrated=True, error_conversion_ppc_cases=15,
                  missing_export_to_error_code_checked=True, xam_party_export_enabled=False,
                  resident_load_does_not_probe_vfs=True,
                  prior_0_15_hardware_result='21 preflight PASS lines; Party ordinal AFF unavailable; stopped at RtlNtStatusToDosError')
    report.update(native_unhandled_fault_report='sdmc:/switch/ufc3/crash-0.150.log',
                  fault_report_preopened_and_roundtrip_checked=True,
                  fault_path_uses_no_stdio_or_normal_logger=True, last_selected_import_captured=True,
                  dynamic_lookup_entry_and_result_flushed=True, applet_exit_reason_logged=True,
                  prior_0_16_hardware_result='23 preflight PASS lines; log ends after Party ordinal B0B; user reports return to Homebrew Menu; cause not established')
    report.update(recoverable_fault_probe_required_for_startup=True, recoverable_fault_probe_runs_before_launch=True,
                  native_fault_resume_verified_in_this_release=False,
                  exception_return_uses_direct_svc_0x28=True, exception_return_avoids_linker_veneer=True,
                  native_fault_probe_register_mask_bits=['x9','x16','x28','fpcr','fpsr','v0','v31'],
                  prior_0_17_hardware_result='Emergency writer roundtrip PASS; optional fault-resume probe FAIL; title entrypoint not executed; no unhandled fault captured')
    report.update(exception_recorded_before_sdk_handlers=True, recovered_exception_state_recorded=True,
                  native_process_stop_wrappers=['svcExitProcess','abort','diagAbortWithResult','svcBreak','__assert_func'],
                  native_stop_operations_forwarded_unchanged=True, native_stop_first_reason_retained=True,
                  native_break_notifications_not_reported_as_termination=True,
                  native_resume_also_checked_on_original_xthread=True, emergency_report_reset_before_title=True,
                  prior_0_18_hardware_result='25 PASS lines; native resume fix PASS; original xstart executed; user reports return to HBMenu; log ends after missing AFF export; emergency report armed without fault')
    report.update(runtime_log_console_sink_enabled=False, diagnostic_status_main_thread_only=True,
                  console_not_updated_during_original_title_execution=True,
                  native_report_base_uses_relocated_text_symbol=True, native_report_rejects_zero_or_unaligned_base=True,
                  retail_error_path_and_dpc_guard_checked_on_original_xthread=True,
                  prior_0_19_hardware_result='27 PASS lines; retail error path PASS; main thread diagAbortWithResult 2B59 (Libnx BadGfxDequeueBuffer); framebufferBegin identified; __start__ absolute-zero report bug found')
    report.update(nt_calendar_imports_selected=['RtlTimeToTimeFields','RtlTimeFieldsToTime'],
                  calendar_conversion_avoids_host_nanosecond_overflow=True, calendar_test_threads=2,
                  calendar_test_valid_cases=12, calendar_test_invalid_cases=15,
                  calendar_test_covers_big_endian_and_canaries=True, calendar_test_weekday_ignored_on_reverse=True,
                  prior_0_20_hardware_result='27 PASS lines; original startup passed Party lookups; no diagnostic framebuffer abort; stopped at RtlTimeToTimeFields LR=823C7AF0; relocated NRO base valid')
    report.update(inprocess_message_dispatch_integrated=True, missing_app_hresult='80070490',
                  system_music_app_registered=False, synthetic_apps_registered_in_title_manager=False,
                  message_import_test_threads=2, message_missing_service_preserves_payload=True,
                  original_message_wrapper_error_path_checked=True, async_message_imports_enabled=True,
                  prior_0_21_hardware_result='29 PASS lines in both sessions; calendar tests PASS on both workers; stopped at XMsgInProcessCall app FA / message 7001B / LR 824B3000')
    report.update(content_license_mask_policy='zero activated licenses; no grant override',
                  content_license_sync_and_overlapped_query=True,
                  message_io_imports_enabled=['XMsgStartIORequest','XMsgStartIORequestEx'],
                  message_io_missing_app_hresult='80070057', message_io_missing_app_last_error=1168,
                  message_io_extended_nonnull_argument_supported=False,
                  message_io_overlapped_completion_uses_original_kernel_helper=True,
                  content_query_test_threads=2, original_823C3870_error_path_checked=True,
                  prior_0_22_hardware_result='31 PASS lines; XMsg missing service error handled; entered original main 8236B020; stopped at XamContentGetLicenseMask LR=8236B048')
if args.startup_probe:
    report.update(counted_string_imports_selected=['RtlInitAnsiString','RtlInitUnicodeString'],
                  counted_strings_borrow_guest_pointer=True, counted_strings_source_unchanged=True,
                  counted_strings_utf16_bytes_big_endian=True, counted_strings_ushort_clamped=True,
                  counted_string_test_threads=2, counted_string_test_cases_per_thread=16,
                  original_823C90F8_event_name_helper_tested=True,
                  prior_0_23_hardware_result='33 PASS lines; license and message IO tests PASS on both workers; stopped at RtlInitAnsiString LR=823C9120, source AppMainThreadEvent')
if args.startup_probe:
    report.update(physical_memory_imports_selected=['MmAllocatePhysicalMemoryEx','MmFreePhysicalMemory',
                      'MmGetPhysicalAddress','MmQueryAllocationSize','MmQueryAddressProtect'],
                  physical_memory_reuses_original_sdk_heaps=True, physical_memory_capacity_bytes=0x20000000,
                  physical_allocation_inclusive_upper_bound_corrected=True,
                  physical_allocation_checked_size_alignment_and_range=True,
                  physical_allocation_exhaustion_returns_null=True,
                  physical_allocation_parent_released_if_child_pin_fails=True,
                  physical_free_rejects_invalid_or_interior_or_released_base=True,
                  physical_free_validation_and_release_share_sdk_global_lock=True,
                  physical_memory_test_threads=2, physical_memory_valid_cases_per_thread=7,
                  physical_memory_invalid_cases_per_thread=12,
                  physical_memory_tests_serialized_after_both_file_tests=True,
                  physical_memory_test_checks_parent_and_child_page_counts=True,
                  original_823C75B0_one_megabyte_allocation_tested=True,
                  guest_cache_flags_are_metadata_only=True, tegra_gpu_allocator_implemented=False,
                  prior_0_24_hardware_result='35 PASS lines; 16 ANSI/UTF16 cases PASS on both workers; original startup created another thread and stopped at MmAllocatePhysicalMemoryEx LR=823C760C, size=1 MiB')
if args.startup_probe:
    memory_provider = json.loads((root / 'reports/linked-memory-verification.json').read_text(encoding='utf-8'))
    report.update(current_xmemory_source_compiled_in_kernel_core=True,
                  baseline_xmemory_object_excluded=True,
                  baseline_replacement_inventory_shared_by_linker_and_report=True,
                  linked_memory_functions_match_current_object=True,
                  linked_memory_verification='reports/linked-memory-verification.json',
                  linked_memory_source_sha256=memory_provider['source_sha256'],
                  linked_memory_object_sha256=memory_provider['object_sha256'],
                  prior_0_25_hardware_result='Preflight FAIL on both workers only at single-page constrained range; 1 MiB original helper and 7 allocation vectors succeeded; stale baseline allocator identified in link map; original title not resumed')
    report.update(prior_0_26_hardware_result='37 PASS lines; physical tests pass on both workers; original thread reaches FscSetCacheElementCount (1024 pages)',
                  filesystem_cache_resize_policy='STATUS_NOT_SUPPORTED; original optional cache fallback and direct SD reads',
                  startup_video_mode='1280x720 60 Hz progressive guest configuration',
                  region_query_policy='ReXGlue NTSC mask 0000FFFF',
                  delay_support='relative and absolute guest times; alertable wait uses SDK APC path',
                  kernel_semaphore_imports=True, main_thread_services_test_workers=2)
    report.update(prior_0_27_hardware_result='39 PASS lines; both new service tests pass; original 823CC5D4 requests semaphore reference',
                  semaphore_object_reference_and_worker_scheduling=True,
                  native_wait_requires_registered_dispatcher_object=True,
                  singleton_guest_affinity_mask_bits=6,
                  blocked_import_recorded_in_native_termination_report=True,
                  import_count_definition_kept_out_of_common_header=True)
    report.update(controller_backend='libnx HID Npad full-controller styles; four slots',
                  controller_face_buttons_mapped_by_physical_position=True,
                  controller_keystrokes='digital press and release snapshots',
                  controller_rumble='libnx vibration devices and error status',
                  guest_raised_exception_service='thread naming (406D1388 and validated record); other records stop',
                  prior_0_28_hardware_result='41 preflight PASS lines; two stops during original title, XamInputGetCapabilities and RtlRaiseException')
    report.update(prior_0_29_hardware_result='Original title names CFileReadThread and AK audio workers; stops in NtWaitForMultipleObjectsEx and KeEnterCriticalRegion',
                  native_multiple_wait_bound=True, critical_regions_bound=True, multiple_wait_test_workers=2)
    report.update(prior_0_30_hardware_result='Both multiwait tests pass; original audio setup reaches ExRegisterTitleTerminateNotification',
                  title_termination_notification_registry_integrated=True,
                  termination_callback_dispatch_enabled=False,
                  native_event_set_reset_bound=True, inline_event_guest_address_tracked=True)
    report.update(prior_0_31_hardware_result='47 PASS lines; title termination notification registered; audio dispatch stopped at 8300EC08',
                  supplemental_audio_functions=audio['callbacks'], supplemental_audio_count=audio['new_functions'],
                  audio_callback_source_sha256=audio['source_sha256'], audio_callback_table_sha256=audio['table_sha256'],
                  audio_vtable_slots_covered=audio['active_callback_slots'], audio_vtable_coverage_checked_before_launch=True)
    report.update(prior_0_32_hardware_result='48 PASS lines; audio vtable passed; original threads reached XAudioGetSpeakerConfig and KeWaitForMultipleObjects',
                  audio_speaker_query_uses_guest_xconfig=True,
                  native_kernel_pointer_wait_bound=True, inline_wait_events_share_signal_registry=True,
                  original_three_event_wait_test_workers=2)
    report.update(prior_0_33_hardware_result='Speaker configuration completed; original title reached XAudioRegisterRenderDriverClient',
                  audio_output_integrated=True, audio_output_backend='SDL2 Horizon PCM 48000 Hz stereo',
                  xma_decoder_integrated=True, xma_codec=json.loads(
                      (root / 'reports/switch-audio-codec.json').read_text(encoding='utf-8')),
                  native_pcm_callback_preflight=True, xma_physical_alias_preflight=True)
    report.update(prior_0_34_hardware_result='Audio setup failed before game launch when MMIO registration requested NoAccess on the shared physical alias',
                  mmio_registration='PPC macro dispatch via MMIOHandler within 7F000000-80000000',
                  xma_mmio_alias_preservation_preflight=True)
    report.update(prior_0_35_hardware_result='53 PASS lines; native PCM consumption and XMA tests passed; title render client registered; stops at guest 83008868 and XAudioGetVoiceCategoryVolume',
                  audio_device_vtables_covered=4, audio_category_gain=1.0,
                  audio_category_volume_float_canary_workers=2)
    report.update(prior_0_36_hardware_result='Audio and callback recovery passed; original title stopped at XamNotifyCreateListener, mask 20 and version 8',
                  title_notification_listeners_bound=True, notification_queue_and_filter_tests=True,
                  notification_last_handle_close_unregisters=True)
    report.update(prior_0_37_hardware_result='56 PASS lines; audio EventManager created; stops at XamGetSystemVersion; DAT not copied to SD',
                  system_version_query_bound=True, system_compatibility_version=0,
                  system_version_profile='Upstream SDK legacy compatibility; no newer dashboard advertised',
                  system_version_abi_preflight=True,
                  original_next_network_call='NetDll_XNetStartup; remains guarded pending a supported implementation')
    report.update(prior_0_38_hardware_result='57 PASS lines; system version query completed; rotated log; stops at NetDll_XNetStartup, LR 823CAA9C',
                  network_bootstrap_integrated=True, network_backend='Horizon BSD service',
                  native_udp_loopback_preflight=True, original_network_startup_helpers_preflight=True,
                  network_bootstrap_functions=5, network_supported_caller=1,
                  network_wsa_guest_layout_size=0x190, network_wsa_vendor_pointer_offset=0x18C,
                  network_version_profile='Winsock 2 bootstrap ABI; remaining guest socket APIs guarded',
                  network_cleanup_reference_counts_verified=True,
                  xbox_live_implemented=False, system_link_implemented=False)
    report.update(prior_0_39_hardware_result='58 PASS lines; native UDP loopback and original network startup passed; stops at XamUserGetXUID with user FFFFFFFF and mask 7',
                  grouped_user_profile_functions=9, local_user_profile_only=True,
                  original_xuid_signin_write_wrappers_preflight=True,
                  profile_settings_read_write_integrated=True, profile_settings_types=[1, 2, 3, 4, 5, 6, 7],
                  profile_content_binary_alias=True, profile_existing_file_replacement_preflight=True,
                  profile_store='sdmc:/switch/ufc3/profile', profile_preflight_store='sdmc:/switch/ufc3/profile-selftest',
                  profile_storage_reopen_and_overlapped_event_preflight=True,
                  user_service_map='reports/boot-service-map.json', complete_boot_checklist=False)
    report.update(prior_0_40_hardware_result='Local identity passed and four profile files matched exact payloads/checksums; preflight fault reading saved SP+84 before profile read',
                  profile_read_caller_frame_size=0x100, profile_read_caller_frame_bounds_checked=True,
                  profile_read_caller_frame_contents_restored=True,
                  hardware_profile_files_verified='reports/hardware-profile-0.40-verification.json')
    report.update(prior_0_41_hardware_result='60 PASS lines; profile read/reopen/event passed; title created SetupManager/DataLoadManager and stopped at ObLookupThreadByThreadId',
                  thread_object_group_functions=3, thread_lookup_and_open_bound=True,
                  thread_object_output_ranges_validated=True, thread_object_references_pinned_under_global_lock=True,
                  guest_priority_query_matches_set_increment=True,
                  original_thread_lookup_and_priority_helpers_preflight=True,
                  thread_object_reference_lifetime_preflight_workers=2)
if args.startup_probe:
    for name in ['graphics-native-runtime', 'graphics-native-dependencies']:
        path = root / 'reports' / (name + '.json')
        integration = json.loads(path.read_text())
        integration['linked_to_runtime'] = True
        integration['nro_sha256'] = report['sha256']
        integration['hardware_frame_rendered'] = False
        path.write_text(json.dumps(integration, indent=2))
    report.update(prior_0_42_hardware_result='62 PASS lines; RenderCmdManager reached VdInitializeEngines, LR 82382440',
                  native_graphics_api_group_functions=21, native_graphics_units=len(graphics['units']),
                  native_gpu_api_preflight=True, native_ring_worker_mem_write_preflight=True,
                  diagnostic_console_released_before_graphics=True,
                  graphics_current_runtime_abi=True, translated_shader_entries=535,
                  original_shader_containers=599, complete_shader_coverage=False,
                  game_frames_hardware_verified=False, gpu_presentation_hardware_verified=False,
                  native_occlusion_queries_supported=False,
                  shader_library_contains_original_containers=True,
                  translated_shader_library='switch/ufc3/ufc3_shaders.dslib')
    report.update(prior_0_43_hardware_result='64 PASS lines; native device/queue/presentation shaders and 1280x720 swapchain created; abort in desktop Window assertion before title resume',
                  gpu_device_creation_hardware_verified_in_version='0.43.0',
                  patched_uam_hardware_selftest_verified_in_version='0.43.0',
                  standalone_presenter_windowless_invalidation=True,
                  standalone_presenter_lifecycle_preflight=True,
                  standalone_presenter_preflight_uses_test_surface_not_system_window=True,
                  graphics_assertions_remain_enabled=True,
                  native_assertion_details_captured_before_forwarding=True,
                  native_assertion_writer_field_roundtrip_preflight=True,
                  native_assertion_emergency_path_uses_no_stdio_or_logger=True,
                  native_assertion_report_fields=['assert_file','assert_line','assert_function','assert_expression'])
    report.update(prior_0_44_hardware_result='67 PASS lines; standalone Presenter lifecycle, 535 shader load and real GPU MMIO/ring preflight passed; title resumed; null identifier detach rejected and GPU interrupt reached guarded KfAcquireSpinLock',
                  gpu_mmio_ring_preflight_hardware_verified_in_version='0.44.0',
                  standalone_presenter_lifecycle_hardware_verified_in_version='0.44.0',
                  gpu_shader_library_load_hardware_verified_in_version='0.44.0',
                  system_gpu_identifier_null_unregister_supported=True,
                  system_gpu_identifier_registration_preserves_memory=True,
                  system_gpu_identifier_destination_atomic=True,
                  grouped_spinlock_imports=4,
                  spinlock_owner_is_big_endian_guest_pcr=True,
                  spinlock_backend='existing SDK guest-memory atomic helpers',
                  spinlock_irql_and_two_worker_preflight=True,
                  spinlock_contended_dispatcher_interrupt_preflight=True,
                  spinlock_mutual_exclusion_preflight_increments=400)
    report.update(prior_0_45_hardware_result='69 PASS lines; spinlock and real interrupt contention passed; title configured 8192-word ring and identifier destination; stopped at legacy ordinal 479 with 19-word PM4 ME_INIT',
                  spinlock_group_hardware_verified_in_version='0.45.0',
                  game_primary_ring_hardware_verified_words=8192,
                  ordinal_479_adapter_scope='Exact UFC3 19-dword ME_INIT verification; no generic APC emulation',
                  ordinal_479_original_name='KiApcNormalRoutineNop',
                  ordinal_479_input_preserved=True,
                  ordinal_479_invalid_ranges_and_all_word_mutations_preflight=True,
                  me_init_native_parser_and_ring_preflight=True,
                  me_init_host_validator_single_bit_mutations=608,
                  ring_reinitialization_resets_write_pointer=True)
    report.update(prior_0_46_hardware_evidence='Current crash only: original_title stopped at KeInitializeDpc, LR 8237DD2C; supplied runtimes are 0.45 / 0.38',
                  grouped_title_dpc_imports=2,
                  dpc_callbacks_dispatched=True,
                  dpc_dispatch_scope='FIFO originating PCR lanes; cooperative logical CPU identity using SDK SetActiveCpu; not a physical CPU scheduler',
                  dpc_duplicate_preserves_arguments=True,
                  dpc_dequeue_before_callback_and_requeue=True,
                  dpc_native_cancellation_supported=True,
                  dpc_interrupt_exit_and_spinlock_lowering_hooks=True,
                  dpc_dispatch_level_and_tls_context_restored=True,
                  dpc_two_worker_abi_and_original_8237C988_preflight=True,
                  dpc_all_six_logical_targets_and_restore_preflight=True,
                  dpc_logical_target_execution_serialized=True)
    report.update(prior_0_47_hardware_result='73 PASS lines; DPC and ME_INIT workers passed; title ME_INIT consumed; renderer allocations started; stopped at RtlTryEnterCriticalSection; unknown inline 24-word VS',
                  dpc_group_hardware_verified_in_version='0.47.0',
                  title_me_init_consumption_hardware_verified_in_version='0.47.0',
                  critical_try_bound=True, critical_group_two_worker_nonblocking_preflight=True,
                  bootstrap_shader_entries=6, bootstrap_vertex_entries=5, bootstrap_pixel_entries=1,
                  total_loaded_shader_entries=541, bootstrap_library_file='switch/ufc3/ufc3_bootstrap_shaders.dslib',
                  bootstrap_wrappers_are_generated_metadata=True, bootstrap_microcode_unchanged=True,
                  bootstrap_identification_exact_only=True, bootstrap_real_ring_preflight=True,
                  gpu_ring_preflight_read_pointer_words=151, bootstrap_shader_state_reset_on_ring_rebind=True,
                  bounded_unknown_shader_capture=True,
                  complex_inline_81_word_pixel_shader_supported=False)
    report.update(prior_0_48_hardware_result='Two runs: 75 PASS lines, 539 shader entries, native bootstrap VS/PS ring preflight passed; no native fault; stopped progressing during renderer constructor with game workers active',
                  critical_group_hardware_verified_in_version='0.48.0',
                  bootstrap_shader_load_and_ring_hardware_verified_in_version='0.48.0',
                  native_guest_worker_priority=59, shader_compiler_service_priority=45,
                  guest_priorities_preserved_logically=True, native_guest_priority_ordering_emulated=False,
                  six_guest_cpus_folded_onto_permitted_cores=True,
                  irq_dispatch_serialized_per_virtual_cpu=True, irq_does_not_hold_global_kernel_lock=True,
                  irq_spin_owner_can_acquire_kernel_lock_preflight=True,
                  renderer_warmed_before_guest_resume=True, compiler_real_busy_worker_preflight=True,
                  independent_watchdog_preflight_seconds=120, independent_watchdog_title_seconds=180,
                  watchdog_uses_emergency_writer_without_logging_mutex=True,
                  shader_compile_timeout_seconds=15, ui_only_paints_requested_frames=True,
                  real_game_draw_swap_display_milestones_logged=True,
                  captured_initializer_position_mask=8, captured_initializer_not_used_as_draw_shader=True)
    report.update(prior_0_49_hardware_result='77 PASS; renderer warmed, compiler under three busy workers PASS in 5 ms; real DRAW and resolve reached; stopped at RtlFillMemoryUlong LR82389848',
                  renderer_and_service_scheduling_hardware_verified_in_version='0.49.0',
                  grouped_rtl_memory_imports=2, rtl_memory_endian_and_prefix_bytes_preflight_workers=2,
                  rtl_memory_preflight_cases_per_worker=20,
                  captured_bootstrap_vertex_shaders_added=2, all_six_bootstrap_programs_in_native_ring_preflight=True,
                  bootstrap_original_xex_programs=4, bootstrap_hardware_capture_programs=2)
    report.update(prior_0_51_hardware_result='82 PASS; both original font workers and14 asset hashes passed;242 real draws and176 swaps reported; stopped at NtCreateMutant LR82FF87F8;motion data missing',
                  font_group_hardware_verified_in_version='0.51.0',startup_fourteen_asset_hashes_hardware_verified_in_version='0.51.0',
                  grouped_mutant_imports=2,mutant_initial_owner_and_recursive_wait_preflight=True,
                  mutant_named_duplicate_preflight=True,mutant_cross_thread_handoff_and_nonowner_rejection_preflight=True,
                  mutant_native_abandonment_preflight=True,mutant_preflight_workers=2)
    report.update(prior_0_52_hardware_result='71 PASS; both mutant workers passed;43 assets verified;worker1 hit short 5s barrier while worker0 continued reading SD;title not launched',
                  mutant_group_hardware_verified_in_version='0.52.0',
                  startup_file_barrier_seconds=60, startup_short_barrier_seconds=5,
                  startup_worker_join_seconds=60, startup_setup_watchdog_seconds=120,
                  startup_file_barrier_preserves_physical_accounting_order=True,
                  startup_stop_reason_written_to_emergency_report=True)
    report.update(prior_0_53_hardware_result='86 PASS;71 hashes and both IO barriers passed; user confirmed second introduction screen; stopped at original audio-interface target8300F720 LR83004768',
                  visible_nonblack_game_image_hardware_verified=True,
                  visible_introduction_hardware_verified_in_version='0.53.0',
                  initial_menu_hardware_verified=True,
                  supplemental_media_callbacks=media['callbacks'], supplemental_media_count=media['new_functions'],
                  supplemental_media_source_sha256=media['source_sha256'], media_vtable_slots_covered=media['active_callback_slots'],
                  media_forwarding_and_adjusted_query_interface_preflight_workers=2,
                  media_semantic_cases_per_worker=6, media_shared_return_original_entry_retained=True)
    report.update(prior_0_54_hardware_result='88 PASS; both208-slot media workers and71 hashes passed;2297 rendered draws; protected stop NtSuspendThread LR823C3D6C',
                  media_group_hardware_verified_in_version='0.54.0',
                  grouped_suspend_resume_functions=2,suspend_thread_import_added=True,
                  native_guest_suspend_counts_one_transaction=True,suspend_count_limit=127,
                  native_suspend_failure_preserves_counts=True,self_suspend_publishes_before_wait=True,
                  native_busy_loop_suspend_resume_preflight=True,suspend_preflight_workers=2,
                  nested_self_suspend_resume_preflight=True,suspend_created_limit_preflight=True)
    report.update(audio_producer_native_priority=59,audio_decoder_native_priority=47,
                  native_audio_services_use_all_allowed_cores=True,
                  native_audio_priority_respects_process_mask=True,
                  audio_underrun_and_max_submission_gap_metrics=True,
                  prior_0_54_fighter_video_visible_but_audio_video_stutter=True,
                  original_ppc_cpu_archive_still_O0=False)
    report.update(prior_0_55_hardware_result='92 PASS; both native suspension workers and71 hashes passed; exit caused by diagnostic Plus shortcut; audio output queue stayed fed after first interval; fighter video still near1fps',
                  suspend_resume_group_hardware_verified_in_version='0.55.0',
                  plus_button_routes_to_game_start=True,minus_button_routes_to_game_back=True,
                  title_buttons_not_used_as_debug_exit=True,
                  startup_watchdog_tracks_ui_heartbeat=True,total_title_playtime_limit_removed=True,
                  fighter_video_performance_still_unresolved=True)
    report.update(prior_0_56_hardware_result='92 PASS;71 asset hashes and both suspend workers passed; user reached Start screen; protected stop RtlMultiByteToUnicodeN LR823C29D4',
                  title_start_screen_hardware_verified_in_version='0.56.0',
                  grouped_text_conversion_imports=2,text_conversion_preflight_workers=2,
                  text_conversion_preflight_cases_per_worker=17,
                  text_conversion_profile='SDK single-byte identity widening; reverse unrepresentable code units become question marks',
                  text_conversion_optional_written_pointer_supported=True,
                  optimized_simd_shuffle_preflight_workers=2,optimized_simd_shuffle_cases_per_worker=40,
                  optimized_original_game_units=283,optimized_cpu_hardware_performance_verified=False)
    report.update(prior_0_70_hardware_result='117 PASS; both fight workers and30 Portuguese file hashes passed; menus in Portuguese confirmed by user; missing original82E82B40 LR82EABAAC',
                  portuguese_menus_hardware_verified_in_version='0.70.0',
                  supplemental_virtual_callbacks=virtual['callbacks'],supplemental_virtual_count=virtual['new_functions'],
                  supplemental_virtual_source_sha256=virtual['source_sha256'],
                  audited_virtual_pointer_slots=virtual['active_callback_slots'],
                  audited_virtual_preflight_workers=2,audited_virtual_semantic_cases_per_worker=7,
                  audited_virtual_groups_registered_before_title=True)
    report.update(prior_0_69_hardware_result='Two sessions114 PASS each; original scene/resource checks passed; user selected arena/referee; missing original82D23878 LR8296A808 and82E38B50 LR82E3A840',
                  supplemental_fight_callbacks=fight['callbacks'],supplemental_fight_count=fight['new_functions'],
                  supplemental_fight_source_sha256=fight['source_sha256'],
                  fight_original_pointer_slots_covered=fight['active_callback_slots'],
                  fight_pointer_runs_preflight_workers=2,
                  portuguese_original_text_assets_selected=True,configured_language_id=9,
                  portuguese_original_text_files=30,portuguese_assets_full_hash_preflight=True,
                  new_shader_captures_not_yet_integrated=True,
                  physical_readonly_alias_and_storage_buffer_shader_issues_unresolved=True)
    report.update(prior_0_68_hardware_result='Two sessions112 PASS each; logon checks passed; user navigated menu/options; missing original callbacks82DE5C18 LR82BD3E50 and8305D1A0 LR8305DF78 in tutorial/fighter selection',
                  menu_and_options_navigation_hardware_verified_in_version='0.68.0',
                  menu_stability_hardware_verified=True,
                  combat_hardware_verified=False,
                  supplemental_scene_callbacks=scene['callbacks'],supplemental_scene_count=scene['new_functions'],
                  supplemental_scene_source_sha256=scene['source_sha256'],
                  scene_vtable_slots_covered=scene['active_callback_slots'],
                  scene_resource_comparator_all_byte_types_preflight=True,
                  scene_resource_preflight_workers=2,scene_resource_preflight_cases_per_worker=512)
    report.update(prior_0_67_hardware_result='110 PASS; voice workers10 checks each; user reached initial menu for1sec; protected stop XNetLogonGetTitleID LR823CE7D4 caller9',
                  initial_menu_hardware_verified_in_version='0.67.0',
                  menu_stability_hardware_verified=True,
                  xnet_logon_queries_bound_imports=2,
                  xnet_title_id_uses_loaded_execution_metadata=True,
                  xnet_machine_id_absent_returns_not_logged_on=True,
                  xnet_machine_id_output_range_validated=True,
                  original_823CE7A8_offline_menu_path_preflight=True,
                  xnet_logon_preflight_workers=2,xnet_logon_preflight_cases_per_worker=21)
    report.update(prior_0_66_hardware_result='108 PASS; duplicate workers30 checks each, timer workers43 each; original title stopped XamVoiceIsActiveProcess LR8304D150',
                  voice_group_bound_imports=4,voice_uses_original_sdk_entries=True,
                  voice_chat_process_active=False,voice_chat_headset_available=False,
                  voice_creation_returns_access_denied_and_null_output=True,
                  voice_audio_game_playback_unchanged=True,voice_preflight_workers=2,
                  voice_preflight_cases_per_worker=10,
                  voice_unimplemented_sdk_stubs_not_registered=True)
    report.update(prior_0_65_hardware_result='Both timer workers passed43 checks; title launched; protected stop NtDuplicateObject LR8312C524, handleF8000330 options0 while accessing save',
                  nt_duplicate_object_sdk_implementation_bound=True,
                  duplicate_real_distinct_handles_share_original_object=True,
                  duplicate_pending_timer_and_closed_source_preflight=True,
                  duplicate_current_thread_and_close_source_preflight=True,
                  duplicate_preflight_workers=2)
    report.update(prior_0_64_hardware_result='Preflight stopped at past absolute deadline fires after5sec; FILETIME1 wrapped to a future steady time; title not launched',
                  timer_wall_to_steady_clamps_expired_before_ns_conversion=True,
                  timer_future_deadline_saturates_to_steady_max=True,
                  timer_deadline_conversion_uses_checked_unsigned_math=True)
    report.update(prior_0_63_hardware_result='104 PASS; offline network query passed; protected stop NtCreateTimer LR8312C4C, synchronization timer type1',
                  nt_timer_group_bound_imports=3,
                  nt_timer_real_native_deadlines_and_wait_signals=True,
                  timer_cancel_state_is_real_nonconsuming_snapshot=True,
                  timer_apc_captures_creator_and_argument_values=True,
                  timer_destructor_quiesces_callbacks=True,
                  native_timer_apc_queue_does_not_borrow_target_context=True,
                  timer_resume_ignored_still_arms=True,
                  timer_preflight_workers=2,
                  timer_native_oneshot_periodic_cancel_and_apc_preflight=True)
    report.update(prior_0_62_hardware_result='103 PASS; achievement, storage and SHA256 workers passed; title enumerated39 achievements; protected stop NetDll_XNetGetEthernetLinkStatus LR828AFB80 caller1',
                  guest_network_link_query_bound=True,
                  guest_console_network_adapter_available=False,
                  network_link_uses_sdk_offline_result=True,
                  host_wifi_not_reported_as_xbox_live=True,
                  original_823CAC28_link_wrapper_preflight=True,
                  link_query_preserves_bsd_refs_and_guest_last_error=True)
    report.update(prior_0_61_hardware_result='101 PASS; both SHA256 workers passed72 cases; user reports save created; protected stop XamUserCreateAchievementEnumerator LR823C366C, title5451085B user0 xuid0 flagsFFFFFFFF offset0 count64',
                  achievement_enumerator_bound=True,
                  achievement_metadata_from_original_xdbf=True,
                  achievement_original_record_count=39,
                  achievement_sdk_serializer_preserved=True,
                  achievement_full_64bit_xuid_in_raw_thunk=True,
                  achievement_offset_user_and_buffer_validation=True,
                  achievement_online_unlocks_not_fabricated=True,
                  achievement_preflight_workers=2,
                  achievement_preflight_cases_per_worker=28)
    report.update(prior_0_60_hardware_result='99 PASS; two storage workers each passed64 checks; title resumed; stopped at XeCryptSha256Init LR82FF6C90 after create-save confirmation; no renderer rejections',
                  sha256_incremental_bound_imports=3,
                  sha256_state_size=100,
                  sha256_exact_sdk_entry_bodies=True,
                  sha256_preflight_workers=2,
                  sha256_preflight_cases_per_worker=72,
                  sha256_known_vectors_and_truncation_verified=True)
    report.update(prior_0_59_hardware_result='80 PASS; both reserved stack frames valid; controlled SD content case7 stop, UINT64_MAX requested capacity truncated by SDK generic thunk to UINT32_MAX; original title not launched',
                  storage_selector_requested_bytes_preserve_full_r6=True,
                  storage_create_content_size_preserve_full_r10=True,
                  storage_64bit_arguments_use_local_raw_thunks=True,
                  storage_64bit_abi_emulator_verified=True)
    report.update(prior_0_57_hardware_result='96 PASS;71 hashes; text and optimized SIMD passed on both workers; video playback intervals around30fps; reached dialog without text; protected stop XamShowDeviceSelectorUI LR822580EC',
                  text_conversion_group_hardware_verified_in_version='0.57.0',
                  optimized_original_cpu_executed_on_hardware_in_version='0.57.0',
                  storage_group_bound_imports=12,storage_preflight_workers=2,
                  storage_uses_real_sd_capacity=True,storage_selection_checks_writable_root_and_requested_bytes=True,
                  storage_content_uses_original_sdk_manager_and_vfs=True,
                  storage_header_readback_and_commit_before_success=True,
                  storage_preflight_isolated_from_title_saves=True,
                  storage_preflight_directory='sdmc:/switch/ufc3/content-selftest-0.150',
                  storage_real_create_enumerate_write_flush_close_reopen_delete_preflight=True,
                  native_file_flush_uses_open_handle_registry_and_fs_commit=True,
                  nt_write_explicit_offset_updates_file_position=True,nt_file_eof_resize_supported=True,
                  integer_vertex_formats_float_inputs_supported=[33,34,35],integer_vertex_format_native_checks=26,
                  dialog_text_rendering_hardware_verified=False)
    report.update(prior_0_58_hardware_result='Native preflight fault VerifyContentStorage+4FB54; read original guestSP70170000+54 without caller reservation; title not launched',
                  storage_preflight_caller_frame_bytes=256,storage_preflight_ninth_argument_offset=84,
                  storage_preflight_caller_frame_layout_and_heap_checked_before_access=True,
                  storage_preflight_caller_frame_contents_and_sp_restored=True,
                  storage_preflight_guard_regression_aarch64_cases=136)
    assets = json.loads((root / 'reports/startup-asset-manifest.json').read_text(encoding='utf-8'))
    report.update(prior_0_50_hardware_result='79 PASS; six-program ring passed; real title SWAP and native display published 720p images; user saw black; stopped at unregistered standard-font target827446B8 LR82315A08; six DAT folders absent on SD',
                  first_title_swap_and_mailbox_present_hardware_verified_in_version='0.50.0',
                  visible_nonblack_game_image_hardware_verified=True,
                  supplemental_font_callbacks=font['callbacks'], supplemental_font_count=font['new_functions'],
                  supplemental_font_source_sha256=font['source_sha256'],font_vtable_slots_covered=font['active_callback_slots'],
                  original_font_method_preflight_workers=2,font_method_value_cases_per_worker=6,
                  startup_required_asset_hashes=assets['files'],startup_required_asset_hash_count=assets['file_count'],
                  startup_required_asset_hashes_checked_via_original_nt_imports=True)
    bootstrap = json.loads((root / 'reports/graphics-bootstrap-shaders.json').read_text(encoding='utf-8'))
    report.update(bootstrap_shader_library_sha256=bootstrap['sha256'], bootstrap_shader_library_bytes=bootstrap['bytes'], bootstrap_offline_dksh_checks=6)
    shader_report=json.loads((root/'reports/manual-vfetch-shader-verification-0.72.json').read_text(encoding='utf-8'))
    fetch_report=json.loads((root/'reports/manual-vfetch-host-verification-0.72.json').read_text(encoding='utf-8'))
    assert shader_report['result']==fetch_report['result']=='PASS' and shader_report['library']==fetch_report['library']
    report.update(prior_0_71_hardware_result='119 PASS; Exhibition fight continued, HUD visible, 3D black; thirteen computed-index vertex shaders rejected for resource ABI; no native event recorded',
                  computed_index_vertex_fetch_shaders=13,computed_index_descriptor_count=32,
                  computed_index_encoded_fetch_slots=[96,127],manual_vertex_fetch_host_cases=14479,
                  translated_shader_library_sha256=shader_report['library']['sha256'],
                  translated_shader_library_bytes=shader_report['library']['bytes'],
                  original_shader_containers_byte_preserved=535,translated_shader_modules_byte_preserved=522,
                  packed_vertex_format_17_cpu_expansion=True,packed_vertex_format_17_layout_low_to_high=[10,11,11],
                  physical_readonly_alias_and_storage_buffer_shader_issues_unresolved=False,
                  physical_readonly_alias_issue_fixed=False,storage_buffer_shader_abi_fixed=True,
                  shader_library_must_be_updated_together_with_nro=True,
                  full_fight_3d_verified=False)
    cube=json.loads((root/'reports/cubemap-shader-verification-0.73.json').read_text(encoding='utf-8'))
    context=json.loads((root/'reports/local-game-context-host-verification-0.73.json').read_text(encoding='utf-8'))
    assert cube['result']==context['result']=='PASS'
    report.update(prior_0_72_hardware_result='119 PASS; incomplete fighters, silent audio, continued loading; PS136/334 array overflow; 256KB readback budget exhausted; XGI context/property requests refused',
                  cube_direction_array_shader_fixes=2,cube_direction_capacity=3,
                  translated_shader_library_sha256=cube['library']['sha256'],
                  translated_shader_library_bytes=cube['library']['bytes'],
                  translated_shader_modules_byte_preserved=520,shader_modules_unchanged_from_0_72=533,
                  small_texture_readback_bytes_per_slot=4<<20,local_xgi_context_property_messages=[0xB0006,0xB0007],
                  local_xgi_host_cases=106,local_xgi_preflight_workers=2,local_xgi_native_cases_per_worker=8,
                  audio_callback_import_progress_observed=True,audio_stall_cause_confirmed=False,
                  loading_completion_hardware_verified=False)
    sdl=json.loads((root/'reports/sdl-audio-patch-0.74.json').read_text())
    sdl_check=json.loads((root/'reports/sdl-audio-wait-emulator-verification-0.74.json').read_text())
    assert sdl['result']==sdl_check['result']=='PASS'
    report.update(prior_0_73_hardware_result='121 PASS; both skin shaders compiled; red fighters; loading stalled; 33181 audio callbacks entered and returned, then no submissions; no crash event',
                  native_sdl_audio_local_library=sdl['library'],native_sdl_audio_library_sha256=sdl['library_sha256'],
                  sdl_wait_completed_buffer_fix=True,sdl_no_playing_buffer_negative_index_fix=True,
                  sdl_audio_aarch64_emulator_cases=10,sdl_old_done_waits_reproduced=3,
                  native_resolve_formats_added=[2,25],resolve_r8_rg16_channel_mapping=True,
                  resolve_r8_rg16_guest_readback=True,current_skin_color_hardware_verified=False,
                  current_audio_recovery_hardware_verified=False)
    packed=json.loads((root/'reports/packed-color-host-verification-0.75.json').read_text())
    assert packed['result']=='PASS'
    report.update(prior_0_74_hardware_result='121 PASS; 105 periodic audio records through end, no crash; red fighters and black fight with HUD; copies15/4/3 and textures4/3 rejected',
                  audio_submission_continuity_hardware_verified_in_version='0.74.0',
                  packed_color_texture_and_resolve_formats=[3,4,15],packed_color_host_cases=196610,
                  shared_constant_upload_bytes=768,previous_shared_upload_reservation_bytes=512,
                  full_shared_upload_overrun_fixed=True,skin_material_observations_maximum=8,
                  packed_resolve_uses_rgba8_intermediate=True,
                  current_skin_color_hardware_verified=False,current_fight_image_hardware_verified=False)


if args.startup_probe:
    render=json.loads((root/'reports/shader-render-verification-0.76.json').read_text())
    assert render['result']=='PASS'
    report.update(translated_shader_library_sha256=render['library']['sha256'],
                  translated_shader_library_bytes=render['library']['bytes'],
                  translated_shader_modules_byte_preserved=render['unchanged_vertex_and_depth_shaders'],
                  render_output_exponent_abi_fixed=True,texture_unsigned_biased_modes_fixed=True,
                  texture_fetch_exponent_abi_fixed=True,texture_result_abi_host_cases=409600,
                  changed_pixel_shaders=render['changed_pixel_shaders'],
                  bounded_intermediate_frame_captures=4,
                  prior_0_75_hardware_result='Red skin; black fight with live HUD; no native exception recorded',
                  current_skin_color_hardware_verified=False,current_fight_image_hardware_verified=False)


if args.startup_probe:
    capture=json.loads((root/'reports/capture-output-host-0.77.json').read_text())
    assert capture['result']=='PASS'
    report.update(deko_debug_validation_enabled=True,
                  deko_validation_library_sha256=hashlib.sha256((dk/'libnx/lib/libdeko3dd.a').read_bytes()).hexdigest(),
                  capture_activation_retained_by_generator=True,capture_completed_file_reopen_verification=True,
                  capture_host_cases=104,capture_draw_trace_files=True,
                  prior_0_76_empty_capture_cause='capture enable setter was absent from generated and linked GPU source',
                  shader_library_unchanged_from='0.76.0',current_capture_on_switch_verified=False)


if args.startup_probe:
    clear=json.loads((root/'reports/resolve-clear-host-gpu-0.78.json').read_text())
    assert clear['result']=='PASS' and clear['production_rectangle_cases']==7776
    assert hashlib.sha256((root/'game/ports/switch/graphics/resolve_clear.inc').read_bytes()).hexdigest()==clear['helper_sha256']
    report.update(resolve_clear_rectangle_preserved=True,resolve_clear_color_and_depth=True,
                  resolve_clear_host_cases=7776,resolve_clear_old_failure_reproduced=True,
                  resolve_clear_six_atlas_faces_preserved_on_host_gpu=True,
                  prior_0_77_capture_archive_analyzed=True,current_fight_image_hardware_verified=False,
                  current_skin_color_hardware_verified=False)


if args.startup_probe:
    policy=json.loads((root/'reports/texture-fetch-policy-host-candidate.json').read_text())
    cache=json.loads((root/'reports/texture-fetch-cache-host-candidate.json').read_text())
    assert policy['result']==cache['result']=='PASS'
    report.update(ufc3_pc_invalid_texture_fetch_policy_matched=True,texture_fetch_type0_accepted=True,
                  vertex_fetch_types_still_rejected=True,texture_fetch_policy_host_cases=policy['cases'],
                  texture_fetch_cache_includes_sampler_type=True,texture_fetch_cache_host_cases=cache['cases'],
                  capture_directory='sdmc:/switch/ufc3/capturas-0.79',
                  current_skin_color_hardware_verified=False,current_fight_image_hardware_verified=False)


if args.startup_probe:
    perf=json.loads((root/'reports/render-performance-host-candidate.json').read_text())
    assert perf['result']=='PASS'
    report.update(deko_debug_validation_enabled=False,
                  deko_release_library_sha256=hashlib.sha256((dk/'libnx/lib/libdeko3d.a').read_bytes()).hexdigest(),
                  automatic_frame_captures_enabled=False,bounded_intermediate_frame_captures=0,
                  gpu_per_draw_profile_disabled_guard=True,resolve_cache_host_format_key=True,
                  resolve_cache_host_cycles=perf['cache_cycles'],profiler_guard_host_cases=perf['profile_guard_cases'],
                  capture_directory='sdmc:/switch/ufc3/capturas-0.81',
                  hardware_fight_rendering_confirmed_in_version='0.79.0',
                  current_performance_hardware_verified=False,current_glitches_hardware_verified=False,
                  battery_savings_measured=False,geometry_range_diagnostic_records_maximum=16)


if args.startup_probe:
    inst=json.loads((root/'reports/instanced-fetch-shader-candidate.json').read_text())
    host=json.loads((root/'reports/instanced-fetch-host-candidate.json').read_text())
    assert inst['result']==host['result']=='PASS'
    report.update(translated_shader_library_sha256=inst['library']['sha256'],
                  translated_shader_library_bytes=inst['library']['bytes'],
                  translated_shader_modules_byte_preserved=179,
                  shader_library_unchanged_from=None,shader_library_base_version='0.76.0',
                  instance_computed_index_shaders=[201,508],instance_fetch_host_cases=host['host_cases'],
                  instance_fetch_logical_descriptors=18,instance_storage_bindings=1,
                  current_glitches_hardware_verified=False,current_performance_hardware_verified=False)


if args.startup_probe:
    native=json.loads((root/'reports/precompiled-instances-host-candidate.json').read_text())
    assert native['result']=='PASS'
    report.update(precompiled_native_instance_vertex_shaders=[201,508],instance_shaders_skip_console_compilation=True,
                  precompiled_instance_lookup_host_cases=2,shader_wait_policy_host_cases=50,
                  shader_compiler_timeout_seconds=120,shader_compiler_progress_interval_seconds=5,
                  prior_0_81_abort_cause='15-second shader compiler watchdog expired; previous compile completed in12.8s',
                  shader_library_unchanged_from='0.81.0',capture_directory='sdmc:/switch/ufc3/capturas-0.82',
                  current_loading_hardware_verified=False,current_glitches_hardware_verified=False)


if args.startup_probe:
    particle=json.loads((root/'reports/particle-fetch-candidate.json').read_text())
    assert particle['result']=='PASS'
    report.update(translated_shader_library_sha256=particle['library']['sha256'],
                  translated_shader_library_bytes=particle['library']['bytes'],
                  translated_shader_modules_byte_preserved=178,shader_library_unchanged_from=None,
                  particle_computed_index_shader=528,vertex_texture_stage_bound=True,
                  vertex_texture_shared_block_separate=True,vertex_texture_host_cases=192256,
                  precompiled_native_instance_vertex_shaders=[201,508,528],precompiled_instance_lookup_host_cases=3,
                  capture_directory='sdmc:/switch/ufc3/capturas-0.150',current_glitches_hardware_verified=False)

if args.startup_probe:
    report.update(fight_dispatch_adapter=0x8258A2F0, fight_dispatch_vtable_offset=36,cpu_fight_recovered_adapter=0x8258A2A0,cpu_fight_recovered_slot=32,cpu_fight_crash_hardware_verified=False)

if args.startup_probe:
    report.update(async_presentation_event_driven=True,async_presentation_slot_fences=True,
                  presentation_fixed_poll_removed=True,simulation_render_decoupled=False,
                  async_legacy_fallback_flag='sdmc:/switch/ufc3/async_render_off.flag',
                  async_presentation_hardware_verified=False)
    report.update(native_memcpy_min_bytes=64,npc_profile_one_shot=False,npc_automatic_snapshot_limit=4,cpu_recent_texture_binding_rows=8,coalesced_constant_updates=True,exact_color_exponent_bits=True,graphics_preferences_persisted=True,complete_graphics_settings_logged=True,npc_raw_inputs_manual_capture=True,xma_full_decoded_blocks=True,readback_staging_pool=True,readback_pool_max_bytes=6291456,detailed_render_profile_period=120,exact_shader_identification_cache=True,ui_540p_projection_correction=True,announcer_introduction_hardware_fixed=False,sixty_fps_hardware_verified=False,native_xthread_stack_bytes=8388608,native_xthread_previous_stack_bytes=16777216,native_thread_failed_create_rolls_back=True,completed_capture_staging_released=True,post_victory_black_screen_hardware_fixed=False,event_driven_paint_skips_duplicate_timeouts=True,idle_surface_recovery_seconds=1,
                  display_notification_timeout_ms=20,manual_material_capture=True,
                  manual_capture_hotkey='ZL+ZR+Plus+X',manual_capture_max_frames=4,
                  material_metadata_max_pairs=1024,material_metadata_max_bytes=16777216,material_capture_reserved_actor_budget=True,manual_capture_readback_bypasses_disabled_auto=True,manual_capture_final_scene=True,
                  green_skin_hardware_fixed=False,battery_savings_measured=False,
                  frame_cap_fps=60,frame_cap_period_ns=16666667,frame_cap_auto_default=True,frame_cap_original_rates=[25,30,50,60],vblank_deadline_sleep=True,battery_reference_clocks_mhz=[1785,768,1600],
                  frame_cap_placement='before original producer Present',frame_cap_uses_sleep=True,
                  frame_cap_catchup_bursts=False,frame_cap_hardware_cadence_verified=False,
                  guest_present_interval_control=True,guest_present_interval_native_cases=37,
                  guest_immediate_interval=0x80000000,guest_fence_bypass=False,
                  display_controls_host_cases=2454,vsync_default_off=True,vsync_menu=True,
                  fps_visibility_menu=True,aa_off_preserves_fsr=True,fsr_aa_optional=True,fsr_rcas_fused_final=True,fsr_full_passes=3,fsr_stage_gpu_timing=True,fsr_540_constant_specialization=True,fsr_packed_hardware_edge_clamp=True,background_vs211_projection_corrected=True,background_context_guard=True,gpu_profile_one_shot=True,gpu_profile_max_frames=3,uniform_alpha_materials=34,uniform_alpha_passing_only=True,uniform_alpha_precompiled=False,uniform_alpha_async=True,frameskip_output_only=True,
                  frameskip_default=0,fsr_diagnostic_stages=4,fsr_black_screen_fix_hardware_verified=False,
                  gpu_16ms_hardware_verified=False,
                  fps_hud_top_left=True,fps_hud_window_seconds=1,fps_hud_position=[12,12],
                  fps_hud_measures='producer frames; not simulation ticks',
                  experimental_540p_setting=True,internal_resolution_default=[1280,720],
                  internal_resolution_config='render_resolution.cfg',internal_resolution_requires_restart=True,
                  fsr_native_bypass=True,fsr_aa_before_easu=True,fsr_gamma_before_easu_once=True,
                  original_game_hud_in_fsr_source=True,engine_timing_diagnostics=True,
                  current_540p_hardware_image_verified=False,current_60fps_hardware_verified=False)
if args.startup_probe:
    report.update(cpu_profile_one_shot=True,gpu_profile_pack_flag=False,performance_dispatch_timing_sample_period=120,cpu_profile_requires_six_combat_windows=True)
(root / 'reports/runtime-build.json').write_text(json.dumps(report, indent=2), encoding='utf-8')
(root / 'reports/kernel-runtime-build.json').write_text(json.dumps(report, indent=2), encoding='utf-8')
if args.guest_threads and not args.title_module:
    (root / 'reports/guest-threads-build.json').write_text(json.dumps(report, indent=2), encoding='utf-8')
if args.title_module:
    (root / ('reports/startup-probe-build.json' if args.startup_probe else 'reports/file-imports-build.json' if args.file_imports else 'reports/kernel-imports-build.json' if args.kernel_imports else 'reports/title-module-build.json')).write_text(json.dumps(report, indent=2), encoding='utf-8')
print(json.dumps(report, indent=2))
