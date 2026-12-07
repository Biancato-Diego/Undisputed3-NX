"""Build/link the real SDK memory runtime for Horizon; cache unchanged units."""
import argparse
import concurrent.futures
import hashlib
import json
import os
import struct
import subprocess
import sys
import time
from pathlib import Path
from prepare_switch_audio import codec, codec_libraries, overlay as audio_overlay
from runtime_build_inputs import STARTUP_BASELINE_REPLACEMENTS

root = Path(__file__).resolve().parent
parser = argparse.ArgumentParser()
parser.add_argument('--devkit', type=Path, default=Path('C:/devkitPro'))
parser.add_argument('--jobs', type=int, default=3)
parser.add_argument('--kernel-core', action='store_true', help='compile the next SDK kernel integration units without replacing the tested NRO')
parser.add_argument('--kernel-link-probe', action='store_true', help='also attempt a kernel-only ELF link and record unresolved dependencies; never package it')
parser.add_argument('--guest-threads', action='store_true', help='link the next XThread integration target')
parser.add_argument('--title-module', action='store_true', help='link the original SDK XEX/UserModule and title TLS target')
parser.add_argument('--kernel-imports', action='store_true', help='link original kernel modules and explicit title import bindings')
parser.add_argument('--file-imports', action='store_true', help='integrate original XFile and Xbox file imports')
parser.add_argument('--startup-probe', action='store_true', help='link all original PPC functions and stop on every unsupported import')
args = parser.parse_args()
if args.startup_probe: args.file_imports = True
if args.file_imports: args.kernel_imports = True
if args.kernel_imports: args.title_module = True
if args.title_module: args.guest_threads = True
if args.guest_threads and not args.kernel_link_probe: parser.error('--guest-threads requires --kernel-core --kernel-link-probe')
if args.kernel_link_probe and not args.kernel_core: parser.error('--kernel-link-probe requires --kernel-core')
dk = args.devkit
sdk = root / 'external/rexglue-win/win-amd64'
source = root / 'external/rexglue-source/rexglue-sdk-0.10.0'
spd = root / 'external/rex-deps/spdlog'
cli = root / 'external/rex-deps/cli11'
out = root / ('build/kernel-core' if args.kernel_core else 'build/runtime')
dist = root / 'runtime-dist/switch/ufc3'
out.mkdir(parents=True, exist_ok=True)
dist.mkdir(parents=True, exist_ok=True)
(root / 'reports').mkdir(exist_ok=True)
if not args.kernel_core: (root / 'reports/runtime-build.json').unlink(missing_ok=True)
subprocess.run([sys.executable, str(root / 'prepare_sdk.py')], check=True)
if args.title_module:
    subprocess.run([sys.executable, str(root / 'prepare_title_module.py')], check=True)
if args.kernel_imports:
    subprocess.run([sys.executable, str(root / 'prepare_import_bindings.py')] +
                   (['--files'] if args.file_imports else []) + (['--startup'] if args.startup_probe else []), check=True)
if args.startup_probe:
    subprocess.run([sys.executable,str(root/'prepare_canvas_rectangles.py')],check=True)
    subprocess.run([sys.executable, str(root / 'prepare_startup_callbacks.py')], check=True)
    subprocess.run([sys.executable, str(root / 'prepare_startup_callbacks.py'), '--audio'], check=True)
    subprocess.run([sys.executable, str(root / 'prepare_font_callbacks.py')], check=True)
    subprocess.run([sys.executable, str(root / 'prepare_media_callbacks.py')], check=True)
    subprocess.run([sys.executable, str(root / 'prepare_scene_callbacks.py')], check=True)
    subprocess.run([sys.executable, str(root / 'prepare_fight_callbacks.py')], check=True)
    subprocess.run([sys.executable, str(root / 'prepare_virtual_callbacks.py')], check=True)
    subprocess.run([sys.executable, str(root / 'prepare_switch_audio.py'), '--devkit', str(dk)], check=True)
    subprocess.run([sys.executable, str(root / 'build_switch_graphics_deps.py')], check=True)
    subprocess.run([sys.executable, str(root / 'build_switch_graphics.py')], check=True)
if not (root / 'sdk-overlay-src/xex_image_reference.h').exists():
    subprocess.run([sys.executable, str(root / 'prepare_xex_image.py')], check=True)
env = os.environ.copy()
env['DEVKITPRO'] = dk.as_posix()
cc = str(dk / 'devkitA64/bin/aarch64-none-elf-g++.exe')
arch = ['-march=armv8-a+crc+crypto', '-mtune=cortex-a57', '-mtp=soft', '-fPIE']
flags = [cc, *arch, '-std=gnu++23', '-O2', '-DNDEBUG', '-D__SWITCH__',
         '-DSPDLOG_COMPILED_LIB', '-DSPDLOG_FMT_EXTERNAL', '-DFMT_HEADER_ONLY',
         '-DSPDLOG_NO_TZ_OFFSET', '-ffunction-sections', '-fdata-sections', '-Wall',
         '-I' + str(root / 'sdk-overlay'), '-I' + str(root / 'include'),
         '-I' + str(root / 'game/ports/switch'), '-isystem', str(sdk / 'include'),
         '-I' + str(root / 'sdk-overlay-src'), '-I' + str(source / 'thirdparty'),
         '-isystem', str(sdk / 'include/utf8cpp'), '-isystem', str(dk / 'libnx/include'),
         '-isystem', str(cli / 'include'), '-isystem', str(spd / 'include')]
if args.startup_probe:
    flags += ['-DUFC3_STARTUP_PROBE', '-I' + str(root / 'game/generated/default')]
sources = [source / ('src/core/' + name + '.cpp') for name in
           ['logging', 'cvar', 'clock', 'memory', 'math_gcc', 'mutex', 'threading', 'byte_stream', 'bit_stream', 'exception_handler',
            'filesystem', 'utf8', 'filesystem_wildcard', 'string_buffer']]
sources += [root / 'sdk-overlay-src/xmemory_switch.cpp', source / 'src/system/mmio_handler.cpp']
sources += [source / ('src/system/' + name + '.cpp') for name in ['thread_state', 'export_resolver', 'function_dispatcher']]
sources += [root / 'sdk-overlay-src/timer_queue_switch.cpp']
sources += [source / ('src/filesystem/' + name + '.cpp') for name in
            ['device', 'entry', 'virtual_file_system', 'devices/host_path_device', 'devices/host_path_entry', 'devices/host_path_file']]
sources += [root / ('game/ports/switch/' + name + '.cpp') for name in
            ['alias_arena_switch', 'guest_memory_switch', 'guest_layout_checks', 'sdk_memory_bridge',
             'memory_access_switch', 'atomic_switch', 'clock_switch', 'env_switch', 'thread_id_switch', 'exception_switch',
             'filesystem_switch', 'mapped_file_switch', 'threading_switch']]
sources += [root / 'game/ports/switch/xex_image_switch.cpp', root / 'sdk-overlay-src/sha256_switch.cpp',
            source / 'thirdparty/crypto/rijndael-alg-fst.c']
sources += [root / 'game/ports/switch/exception_entry_switch.S']
sources += [spd / ('src/' + name + '.cpp') for name in
            ['spdlog', 'async', 'cfg', 'color_sinks', 'file_sinks', 'stdout_sinks']]
sources += [root / 'runtime/main.cpp', root / 'runtime/game_image_checks.cpp', root / 'runtime/game_storage.cpp', root / 'runtime/thread_checks.cpp']
if args.kernel_core:
    sources = [source / ('src/system/' + name + '.cpp') for name in [
        'runtime', 'kernel_state', 'kernel_module', 'user_module', 'xthread', 'xevent', 'xfile',
        'xmutant', 'xsemaphore', 'xtimer', 'xiocompletion', 'xnotifylistener', 'xenumerator',
        'xsymboliclink', 'xobject', 'xmodule', 'guest_path', 'util/object_table', 'util/native_list',
        'util/xdbf_utils', 'util/gameinfo_utils', 'xam/app_manager', 'xam/content_manager',
        'xam/user_profile', 'embedded_metadata', 'achievement_manager', 'achievements', 'ppc_types',
        'entry_table', 'module', 'thread', 'thread_state', 'export_resolver', 'function_dispatcher']]
    sources += [source / ('src/kernel/xboxkrnl/xboxkrnl_' + name + '.cpp') for name in
                ['memory', 'rtl', 'threading', 'io', 'io_info', 'modules', 'strings', 'xconfig']]
    sources = [root / ('sdk-overlay-src/' + path.stem + '_switch.cpp')
               if path.parent == source / 'src/system' and path.stem in ('runtime', 'kernel_state', 'xevent', 'xthread', 'xtimer')
               else path for path in sources]
    sources += [root / 'game/ports/switch/host_path_switch.cpp']
    sources += [root / ('game/ports/switch/' + name + '.cpp') for name in ['fiber_root_switch', 'dynlib_switch', 'seh_switch']]
    sources += [root / 'sdk-overlay-src/xex_headers_switch.cpp']
    if args.title_module:
        sources = [root / 'sdk-overlay-src/user_module_switch.cpp' if path == source / 'src/system/user_module.cpp' else path for path in sources]
        sources = [path for path in sources if path.name != 'xex_headers_switch.cpp']
        sources += [root / 'sdk-overlay-src/xex_module_switch.cpp']
        sources += [root / 'sdk-overlay-src/kernel_settings_switch.cpp']
    if args.kernel_imports:
        sources = [root / 'sdk-overlay-src/kernel_module_switch.cpp' if path == source / 'src/system/kernel_module.cpp' else path for path in sources]
        sources = [root / 'sdk-overlay-src/xevent_imports_switch.cpp' if path.name == 'xevent_switch.cpp' else path for path in sources]
        sources += [root / ('sdk-overlay-src/' + name + '.cpp') for name in ['xboxkrnl_module_switch', 'video_variables_switch', 'native_import_bindings']]
        sources += [source / 'src/kernel/xam/xam_module.cpp', root / 'sdk-overlay-src/xam_info_switch.cpp', root / 'sdk-overlay-src/xboxkrnl_ob_switch.cpp']
        sources += [root / 'game/ports/switch/kernel_imports_switch.cpp', root / 'game/ports/switch/threading_switch.cpp']
    if args.file_imports:
        replacements = {source / 'src/system/xfile.cpp': root / 'sdk-overlay-src/xfile_switch.cpp',
                        source / 'src/kernel/xboxkrnl/xboxkrnl_io.cpp': root / 'sdk-overlay-src/xboxkrnl_io_switch.cpp',
                        source / 'src/kernel/xboxkrnl/xboxkrnl_io_info.cpp': root / 'sdk-overlay-src/xboxkrnl_io_info_switch.cpp'}
        sources = [replacements.get(path, path) for path in sources]
        sources += [root / 'runtime/file_import_checks.cpp']
        sources += [root / 'sdk-overlay-src/host_path_file_switch.cpp', root / 'game/ports/switch/filesystem_switch.cpp']
    if args.startup_probe:
        sources = [root / ('sdk-overlay-src/' + path.stem + '_switch.cpp')
                   if path.parent == source / 'src/kernel/xboxkrnl' and path.stem in
                   ('xboxkrnl_memory', 'xboxkrnl_threading') else path for path in sources]
        sources += [root / 'game/ports/switch/startup_gate.cpp', root / 'sdk-overlay-src/startup_import_traps.cpp']
        sources = [root / STARTUP_BASELINE_REPLACEMENTS[path.stem]
                   if path.stem in STARTUP_BASELINE_REPLACEMENTS else path for path in sources]
        for replacement in STARTUP_BASELINE_REPLACEMENTS.values():
            if root / replacement not in sources: sources.append(root / replacement)
        sources += [root / 'game/ports/switch/dpc_switch.cpp']
        sources += [root / 'game/ports/switch/termination_switch.cpp']
        sources += [root / 'game/ports/switch/xmsg_inprocess_switch.cpp']
        sources += [root / 'game/ports/switch/content_license_switch.cpp']
        sources += [root / 'game/ports/switch/content_storage_switch.cpp']
        sources += [root / 'sdk-overlay-src/xboxkrnl_sha256_switch.cpp']
        sources += [root / 'sdk-overlay-src/xam_achievements_switch.cpp']
        sources += [root / 'sdk-overlay-src/xam_voice_switch.cpp']
        sources += [root / 'game/ports/switch/video_mode_switch.cpp']
        sources += [root / 'game/ports/switch/graphics/xboxkrnl_video_native.cpp']
        sources += [root / 'game/ports/switch/speaker_config_switch.cpp']
        sources += [root / 'game/ports/switch/notification_switch.cpp']
        sources += [root / 'game/ports/switch/network_startup_switch.cpp']
        sources += [root / 'game/ports/switch/user_identity_switch.cpp',
                    root / 'game/ports/switch/profile_settings_switch.cpp',
                    root / 'runtime/user_profile_checks.cpp']
        sources += [root / 'game/ports/switch' / name for name in ['audio_runtime_switch.cpp', 'audio_switch.cpp']]
        sources += [audio_overlay / name for name in ['audio_system_switch.cpp', 'xma_context_switch.cpp', 'xma_decoder_switch.cpp']]
        sources += [source / 'src/audio' / name for name in ['audio_driver.cpp', 'downmix.cpp', 'xma_register_file.cpp']]
        sources += [source / 'src/core' / name for name in ['bit_map.cpp', 'ring_buffer.cpp']]
        sources += [root / 'game/ports/switch/title_input_switch.cpp',
                    root / 'game/ports/switch/thread_name_switch.cpp']
        sources += [root / 'game/generated/startup-callbacks' / name for name in
                    ['ufc3_callback_recomp.cpp', 'ufc3_audio_callbacks.cpp', 'ufc3_font_callbacks.cpp', 'ufc3_media_callbacks.cpp', 'ufc3_scene_callbacks.cpp', 'ufc3_fight_callbacks.cpp', 'ufc3_virtual_callbacks.cpp']]
        sources = [root / 'sdk-overlay-src/xboxkrnl_modules_switch.cpp' if path == source / 'src/kernel/xboxkrnl/xboxkrnl_modules.cpp' else path for path in sources]
        sources += [source / 'src/kernel/xboxkrnl/xboxkrnl_error.cpp']
        sources = [root / 'sdk-overlay-src/xboxkrnl_rtl_switch.cpp'
                   if path == source / 'src/kernel/xboxkrnl/xboxkrnl_rtl.cpp' else path for path in sources]
# Hash header contents, not timestamps: preparing identical overlays should
# not invalidate every translation unit during iterative runtime integration.
digest = hashlib.sha256()
for directory in [root / 'sdk-overlay', root / 'sdk-overlay-src', root / 'game/ports/switch', root / 'include', sdk / 'include', cli / 'include']:
    for header in sorted(directory.rglob('*')):
        if header.is_file() and header.suffix in ('.h', '.hpp', '.inl'):
            if root / 'game/ports/switch/graphics' in header.parents: continue
            digest.update(str(header).encode()); digest.update(header.read_bytes())
header_digest = digest.hexdigest()

def compile_unit(src):
    key = src.stem
    # Video canvas is a startup setting shared by both video exports.

    obj = out / (key + '.o')
    extra = []
    if key in ('ufc3_callback_recomp', 'ufc3_audio_callbacks', 'ufc3_font_callbacks', 'ufc3_media_callbacks', 'ufc3_scene_callbacks', 'ufc3_fight_callbacks', 'ufc3_virtual_callbacks'):
        extra += ['-include', str(root / 'game/ports/switch/recomp_support.h')]
    dependencies = ''
    if key=='audio_switch':
        dependencies=hashlib.sha256((root/'game/ports/switch/audio_delivery.inc').read_bytes()).hexdigest()
    if key == 'file_import_checks':
        dependencies = hashlib.sha256((root / 'runtime/startup_asset_manifest.h').read_bytes()).hexdigest()
    if key in ('title_input_switch','video_mode_switch','xboxkrnl_video_native','startup_probe_main'):
        dependencies=hashlib.sha256((root/'game/ports/switch/graphics/render_capture.inc').read_bytes()).hexdigest()
        dependencies = hashlib.sha256(dependencies.encode() + (root / 'game/ports/switch/graphics/overlay_state.inc').read_bytes() + (root / 'game/ports/switch/graphics/video_config.inc').read_bytes() + (root/'game/ports/switch/graphics/language_choice.inc').read_bytes()).hexdigest()
    if key == 'title_input_switch':
        dependencies=hashlib.sha256(dependencies.encode()+(root/'game/ports/switch/rumble_policy.inc').read_bytes()).hexdigest()
    if key == 'xboxkrnl_video_native':
        dependencies = hashlib.sha256(dependencies.encode() + (root / 'game/ports/switch/graphics/fullscreen_scaler.inc').read_bytes()).hexdigest()
    if key in ('title_input_switch','video_mode_switch','xboxkrnl_video_native','startup_probe_main'):
        dependencies=hashlib.sha256(dependencies.encode()+(root/'game/ports/switch/graphics/performance_controls.inc').read_bytes()).hexdigest()
    if key == 'video_mode_switch':
        dependencies=hashlib.sha256(dependencies.encode()+(root/'game/ports/switch/graphics/adaptive_step.inc').read_bytes()).hexdigest()
        dependencies = hashlib.sha256(dependencies.encode() + (root/'game/ports/switch/graphics/frame_pacing.inc').read_bytes()).hexdigest()
        dependencies = hashlib.sha256(dependencies.encode() + (root/'game/ports/switch/graphics/guest_present_interval.inc').read_bytes()).hexdigest()
        dependencies = hashlib.sha256(dependencies.encode() + (root/'game/ports/switch/guest_fence_wait.inc').read_bytes()).hexdigest()
        dependencies = hashlib.sha256(dependencies.encode() + (root/'game/ports/switch/cpu_bulk_switch.inc').read_bytes()).hexdigest()
        dependencies = hashlib.sha256(dependencies.encode() + (root / 'game/ports/switch/graphics/internal_canvas.inc').read_bytes() + (root/'game/ports/switch/graphics/canvas_rectangles.inc').read_bytes()).hexdigest()
    if key == 'content_storage_switch':
        dependencies = hashlib.sha256((root / 'game/ports/switch/storage_import_thunks.inc').read_bytes()).hexdigest()
    if key == 'xmsg_inprocess_switch':
        dependencies = hashlib.sha256((root / 'game/ports/switch/local_game_context.inc').read_bytes()).hexdigest()
    if key == 'xam_achievements_switch':
        dependencies = hashlib.sha256((root / 'game/ports/switch/achievement_provider.inc').read_bytes()).hexdigest()
    if key == 'network_startup_switch':
        dependencies = hashlib.sha256((root / 'game/ports/switch/network_link.inc').read_bytes() +
                                      (root / 'game/ports/switch/network_logon.inc').read_bytes()).hexdigest()
    if key == 'xboxkrnl_threading_switch':
        dependencies = hashlib.sha256((root / 'game/ports/switch/native_apc_lock.inc').read_bytes()).hexdigest()
    if key == 'threading_switch':
        dependencies = hashlib.sha256((root / 'game/ports/switch/scheduler_policy.inc').read_bytes() +
                                      (root / 'game/ports/switch/guest_suspend_bridge.inc').read_bytes() +
                                      (root / 'game/ports/switch/timer_deadline.inc').read_bytes()).hexdigest()
    if key in ('video_mode_switch','threading_switch'):
        dependencies=hashlib.sha256(dependencies.encode()+(root/'game/ports/switch/cpu_sampling_api.inc').read_bytes()+(root/'game/ports/switch/cpu_sampling_switch.inc').read_bytes()).hexdigest()
    if key == 'dpc_switch':
        dependencies = hashlib.sha256((root / 'game/ports/switch/dpc_queue.inc').read_bytes()).hexdigest()
    if key == 'xboxkrnl_video_native':
        dependencies = hashlib.sha256((root / 'game/ports/switch/graphics/ufc3_gpu.h').read_bytes() +
                                      (root / 'game/ports/switch/graphics/me_init_packet.inc').read_bytes()).hexdigest()
    if src.parent == audio_overlay or key in ('audio_runtime_switch', 'audio_switch'):
        extra += ['-I' + str(audio_overlay), '-isystem', str(codec),
                  '-isystem', str(dk / 'portlibs/switch/include'), '-D_REENTRANT']
        audio_digest = hashlib.sha256()
        for header in sorted(audio_overlay.rglob('*.h')):
            audio_digest.update(header.read_bytes())
        for header in ('config.h', 'libavutil/avconfig.h'):
            audio_digest.update((codec / header).read_bytes())
        dependencies = audio_digest.hexdigest()
        if key == 'audio_runtime_switch':
            dependencies = hashlib.sha256(dependencies.encode()+(root/'game/ports/switch/audio_health.inc').read_bytes()).hexdigest()
    if key == 'timer_queue_switch':
        include = source / 'thirdparty/disruptorplus/include'
        extra = ['-isystem', str(include)]
        sha = hashlib.sha256()
        for header in sorted(include.rglob('*.hpp')): sha.update(header.read_bytes())
        dependencies = sha.hexdigest()
    signature = hashlib.sha256((json.dumps(flags + extra) + header_digest + dependencies + str(src)).encode() + src.read_bytes()).hexdigest()
    stamp = out / (key + '.signature')
    if obj.exists() and stamp.exists() and stamp.read_text() == signature:
        return {'source': str(src.relative_to(root)), 'returncode': 0, 'cached': True, 'bytes': obj.stat().st_size}
    stamp.unlink(missing_ok=True)
    cmd = (flags + extra) if src.suffix in ('.cpp', '.c') else [cc, *arch, '-D__SWITCH__']
    start = time.monotonic()
    log = out / (key + '.log')
    with log.open('w', encoding='utf-8') as stream:
        result = subprocess.run(cmd + ['-c', str(src), '-o', str(obj)], stdout=stream, stderr=subprocess.STDOUT, env=env)
    row = {'source': str(src.relative_to(root)), 'returncode': result.returncode, 'cached': False,
           'seconds': round(time.monotonic() - start, 2), 'bytes': obj.stat().st_size if not result.returncode else 0}
    print(json.dumps(row), flush=True)
    if result.returncode: print(log.read_text(encoding='utf-8', errors='replace')[-10000:], flush=True)
    else: stamp.write_text(signature)
    return row

if len({s.stem for s in sources}) != len(sources): raise SystemExit('Duplicate object names')
with concurrent.futures.ThreadPoolExecutor(max_workers=max(1, args.jobs)) as pool:
    rows = list(pool.map(compile_unit, sources))
(root / ('reports/kernel-core-compile.json' if args.kernel_core else 'reports/runtime-compile.json')).write_text(json.dumps(rows, indent=2), encoding='utf-8')
if any(r['returncode'] for r in rows): raise SystemExit('Runtime compilation failed')
if args.kernel_core:
    archive = out / 'libufc3-kernel-core.a'
    for row in rows:
        data = (out / (Path(row['source']).stem + '.o')).read_bytes()
        if data[:6] != b'\x7fELF\x02\x01' or struct.unpack_from('<H', data, 18)[0] != 183:
            raise SystemExit('Kernel object is not ELF64 AArch64')
    commands = 'CREATE ' + archive.as_posix() + '\n'
    # Weak stopping fallbacks must not satisfy references before selected SDK
    # implementations are extracted. Link that object after both archives.
    archive_sources = [path for path in sources if path.stem != 'startup_import_traps']
    commands += ''.join('ADDMOD ' + (out / (path.stem + '.o')).as_posix() + '\n' for path in archive_sources)
    commands += 'SAVE\nEND\n'
    subprocess.run([str(dk / 'devkitA64/bin/aarch64-none-elf-ar.exe'), '-M'], input=commands, text=True, check=True)
    symbols = subprocess.check_output([str(dk / 'devkitA64/bin/aarch64-none-elf-nm.exe'), '-C', '--defined-only', str(archive)], text=True)
    required = ['rex::Runtime::Setup(', 'rex::system::KernelState::KernelState(',
                'rex::system::XThread::Create(', '__imp__NtCreateEvent', '__imp__RtlEnterCriticalSection',
                'ufc3::nx::AbsoluteHostPath(']
    for name in required:
        if not any(' T ' in line and name in line for line in symbols.splitlines()):
            raise SystemExit('Kernel archive implementation missing: ' + name)
    report = {'compiled_kernel_units': len(rows), 'archive': str(archive.relative_to(root)),
              'bytes': archive.stat().st_size, 'sha256': hashlib.sha256(archive.read_bytes()).hexdigest(),
              'architecture': 'AArch64', 'verified_symbols': required,
              'linked_kernel_state': False, 'kernel_initialization_tested': False, 'replaced_nro': False}
    if args.kernel_link_probe:
        probe = root / ('runtime/startup_probe_main.cpp' if args.startup_probe else 'runtime/file_imports_main.cpp' if args.file_imports else 'runtime/kernel_imports_main.cpp' if args.kernel_imports else 'runtime/title_module_main.cpp' if args.title_module else 'runtime/guest_threads_main.cpp' if args.guest_threads else 'runtime/kernel_link_probe.cpp')
        with (out / 'kernel_link_probe.log').open('w', encoding='utf-8') as stream:
            result = subprocess.run(flags + ['-c', str(probe), '-o', str(out / 'kernel_link_probe.o')],
                                    stdout=stream, stderr=subprocess.STDOUT, env=env)
        if result.returncode: raise SystemExit((out / 'kernel_link_probe.log').read_text(encoding='utf-8', errors='replace'))
        baseline = root / 'build/runtime'
        rows = json.loads((root / 'reports/runtime-compile-0.5.json').read_text(encoding='utf-8'))
        objects = [baseline / (Path(row['source']).stem + '.o') for row in rows if row['source'] != 'runtime\\main.cpp']
        if args.kernel_imports: objects = [obj for obj in objects if obj.stem != 'threading_switch']
        if args.file_imports: objects = [obj for obj in objects if obj.stem not in ('host_path_file', 'filesystem_switch')]
        if args.startup_probe: objects = [obj for obj in objects if obj.stem not in STARTUP_BASELINE_REPLACEMENTS]
        if any(not obj.is_file() for obj in objects): raise SystemExit('Missing baseline runtime objects for link probe')
        command = [cc, *arch, '-specs=' + str(dk / 'libnx/switch.specs'), str(out / 'kernel_link_probe.o')]
        command += [str(obj) for obj in objects]
        cpu_archives = [root / 'build/cpu-O0/libufc3-ppc.a']
        if args.startup_probe:
            if any('generated' in str(obj) or obj.stem.startswith('ufc3_recomp.') for obj in objects):
                raise SystemExit('Unverified direct game object in baseline link inputs')
            optimized = json.loads((root / 'reports/optimized-cpu-build.json').read_text(encoding='utf-8'))
            verified = json.loads((root / 'reports/cpu-archive-verification-O2.json').read_text(encoding='utf-8'))
            optimized_archive = root / optimized['archive']
            with optimized_archive.open('rb') as stream:
                actual_sha = hashlib.file_digest(stream, 'sha256').hexdigest()
            if not (optimized['optimization'] == 'O2' and optimized['generated_units'] == 283
                    and verified['optimization'] == '2' and verified['members'] == 283
                    and verified['all_members_aarch64'] and verified['original_game_functions'] == 65887
                    and verified['weak_game_aliases_verified'] == 65887
                    and all(flag in optimized['flags'] for flag in ('-O2', '-fwrapv', '-fno-strict-aliasing', '-ffp-contract=off'))
                    and '-ffast-math' not in optimized['flags'] and '-Ofast' not in optimized['flags']
                    and actual_sha == optimized['archive_sha256'] == verified['sha256']):
                raise SystemExit('Optimized game CPU archive has not passed complete verification')
            # Every original game body comes from O2. Retain O0 after it only
            # for the historical native adapter objects bundled in that archive.
            cpu_archives.insert(0, optimized_archive)
            report['cpu_archive'] = optimized['archive']
            report['cpu_archive_sha256'] = actual_sha
            report['cpu_optimization'] = 'O2'
        command += [str(archive), *(str(path) for path in cpu_archives), '-L' + str(dk / 'libnx/lib'), '-lnx',
                    '-Wl,-Map,' + str(out / 'kernel-probe.map'), '-o', str(out / 'kernel-probe.elf')]
        if args.startup_probe:
            # Keep immutable originals for differential verification even when
            # their public aliases are replaced by local canvas overrides.
            command += ['-Wl,-u,__imp__sub_' + address for address in ('82CD3328', '82E828F0', '82CC4658')]
            command += ['-Wl,--start-group', str(root / 'build/graphics/native-runtime/libufc3-graphics.a'),
                        str(root / 'build/graphics/native-deps/libufc3-uam-isolated.a'),
                        str(root / 'build/graphics/native-deps/libspirv-cross-glsl.a'),
                        str(root / 'build/graphics/native-deps/libspirv-cross-core.a'), str(archive),
                        '-ldeko3d', '-Wl,--end-group']  # release backend: avoid per-command validation during play
            command += [str(out / 'startup_import_traps.o'), str(archive)]
            from prepare_sdl_audio import main as prepare_local_sdl_audio
            sdl_library=prepare_local_sdl_audio()
            command += [*(str(path) for path in codec_libraries), '-L' + str(dk / 'portlibs/switch/lib'),
                        str(sdl_library), '-lEGL', '-lglapi', '-ldrm_nouveau', '-lnx', '-lm']
            command += ['-Wl,--wrap=' + name for name in ['svcExitProcess', 'abort', 'diagAbortWithResult', 'svcBreak', '__assert_func']]
        log = out / 'kernel-probe-link.log'
        with log.open('w', encoding='utf-8') as stream:
            result = subprocess.run(command, stdout=stream, stderr=subprocess.STDOUT, env=env)
        details = log.read_text(encoding='utf-8', errors='replace')
        report['kernel_probe_linked'] = result.returncode == 0
        report['linked_kernel_state'] = result.returncode == 0
        report['kernel_probe_link_log'] = str(log.relative_to(root))
        if args.startup_probe and result.returncode == 0:
            import re
            link_map = (out / 'kernel-probe.map').read_text(encoding='utf-8', errors='replace')
            legacy_game_objects = sorted(set(re.findall(
                r'cpu-O0[/\\]libufc3-ppc\.a\((ufc3_(?:recomp\.[^)]*|init\.o|register\.o))\)', link_map)))
            if legacy_game_objects:
                raise SystemExit('Unoptimized game objects leaked into optimized title link: ' + str(legacy_game_objects))
            report['no_unoptimized_generated_game_objects_linked'] = True
        if result.returncode:
            import re
            missing = sorted(set(re.findall(r"undefined reference to [`']([^'\n]+)'", details)))
            (root / 'reports/kernel-link-dependencies.json').write_text(json.dumps({
                'link_succeeded': False, 'unresolved_symbols': missing,
                'log': str(log.relative_to(root)), 'replaced_nro': False}, indent=2), encoding='utf-8')
            report['unresolved_kernel_probe_symbols'] = len(missing)
        else:
            (root / 'reports/kernel-link-dependencies.json').write_text(json.dumps({
                'link_succeeded': True, 'unresolved_symbols': [],
                'log': str(log.relative_to(root)), 'replaced_nro': False}, indent=2), encoding='utf-8')
    (root / 'reports/kernel-core-build.json').write_text(json.dumps(report, indent=2), encoding='utf-8')
    print(json.dumps(report, indent=2))
    raise SystemExit(0)
elf = out / 'ufc3-runtime.elf'
link = [cc, *arch, '-specs=' + str(dk / 'libnx/switch.specs')]
link += [str(out / (s.stem + '.o')) for s in sources]
archive = root / 'build/cpu-O0/libufc3-ppc.a'
if not archive.exists(): raise SystemExit('Compile the local UFC3 PPC archive first')
link += [str(archive)]
link += ['-L' + str(dk / 'libnx/lib'), '-lnx', '-Wl,-Map,' + str(out / 'ufc3-runtime.map'), '-o', str(elf)]
with (out / 'link.log').open('w', encoding='utf-8') as stream:
    result = subprocess.run(link, stdout=stream, stderr=subprocess.STDOUT, env=env)
if result.returncode: raise SystemExit((out / 'link.log').read_text(encoding='utf-8', errors='replace')[-16000:])
nacp = out / 'ufc3-runtime.nacp'
subprocess.run([str(dk / 'tools/bin/nacptool.exe'), '--create', 'UFC3 - Native Runtime', 'UFC3 Switch port', '0.5.0', str(nacp)], check=True)
nro = dist / 'ufc3-runtime.nro'
subprocess.run([str(dk / 'tools/bin/elf2nro.exe'), str(elf), str(nro), '--nacp=' + str(nacp),
                '--icon=' + str(root / 'runtime/assets/ufc3-icon.jpg')], check=True)
data = elf.read_bytes()
if data[:6] != b'\x7fELF\x02\x01' or struct.unpack_from('<H', data, 18)[0] != 183: raise SystemExit('Invalid architecture')
data = nro.read_bytes()
if data[16:20] != b'NRO0': raise SystemExit('Invalid NRO header')
image_size = struct.unpack_from('<I', data, 24)[0]
if image_size > len(data): raise SystemExit('Truncated NRO image')
segments = {}
previous_end = 0
for name, offset in [('text', 32), ('rodata', 40), ('data', 48)]:
    start, size = struct.unpack_from('<II', data, offset)
    if start % 4096 or start < previous_end or start + size > image_size:
        raise SystemExit('Invalid NRO segment: ' + name)
    segments[name] = {'offset': start, 'size': size}
    previous_end = start + size
if data[image_size:image_size + 4] != b'ASET': raise SystemExit('Missing NRO assets')
nacp_offset, nacp_size = struct.unpack_from('<QQ', data, image_size + 24)
if nacp_size != 0x4000 or image_size + nacp_offset + nacp_size > len(data):
    raise SystemExit('Invalid NACP extent')
title = data[image_size + nacp_offset:][:512].split(b'\0')[0].decode('utf-8')
if title != 'UFC3 - Native Runtime': raise SystemExit('Incorrect NACP title')
symbols = subprocess.check_output([str(dk / 'devkitA64/bin/aarch64-none-elf-nm.exe'),
                                  '-C', '--defined-only', str(elf)], text=True)
required = ['rex::memory::Memory::Initialize()', 'ufc3::nx::LoadOriginalXexImage(',
            'rex::thread::Thread::Create(', 'rex::runtime::ThreadState::Bind(',
            'rex::runtime::FunctionDispatcher::Execute(', 'rex::thread::WaitMultiple(',
            'rex::filesystem::VirtualFileSystem::ResolvePath(', 'rex::filesystem::FileHandle::OpenExisting(',
            'ufc3::nx::MountGameStorage(',
            'ufc3_dispatch_exception', '__libnx_exception_entry',
            '__imp__sub_82B4E130', '__imp__sub_82B4CB68']
for name in required:
    if not any(' T ' in line and name in line for line in symbols.splitlines()):
        raise SystemExit('Required implementation missing from ELF: ' + name)
with nro.open('rb') as stream: sha = hashlib.file_digest(stream, 'sha256').hexdigest()
report = {'artifact': str(nro.relative_to(root)), 'bytes': nro.stat().st_size, 'sha256': sha,
          'version': '0.5.0', 'real_sdk_vfs': True, 'native_positional_file_io': True,
          'native_sdk_threads': True, 'real_sdk_thread_state_and_dispatcher': True,
          'kernel_state_integrated': False, 'game_entrypoint_executed': False,
          'runtime_units': len(rows), 'real_sdk_memory_manager': True,
          'format_validation': 'passed', 'segments': segments, 'title': title,
          'linked_implementations': required,
          'game_functions_linked': ['sub_82B4E130', 'sub_82B4CB68'],
          'loads_complete_xex_image': True,
          'hardware_tested': False, 'boots_full_game': False}
(root / 'reports/runtime-build.json').write_text(json.dumps(report, indent=2), encoding='utf-8')
print(json.dumps(report, indent=2))
