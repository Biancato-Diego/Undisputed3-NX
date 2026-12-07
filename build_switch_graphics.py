"""Compile the native GPU path against the current UFC3 runtime ABI."""
from pathlib import Path
import concurrent.futures
import hashlib
import json
import struct
import subprocess

ROOT = Path(__file__).resolve().parent
SDK = ROOT / 'external/rex-deps/rexglue-sdk-nx-678f3ff20ef4229b2653410da7e8328973b2f081'
GPU = ROOT / 'game/ports/switch/graphics'
OUT = ROOT / 'build/graphics/native-runtime'
OUT.mkdir(parents=True, exist_ok=True)
subprocess.run(['python', str(ROOT / 'build_fsr.py')], check=True)
subprocess.run(['python', str(ROOT / 'prepare_switch_graphics.py')], check=True)
includes = [GPU / 'include', GPU, ROOT / 'include', ROOT / 'sdk-overlay',
            ROOT / 'external/rexglue-win/win-amd64/include', SDK / 'include',
            ROOT / 'external/rex-deps/SPIRV-Cross-f11ba9f0b21ba8fc15153d50a2a1ae31ab1cf8f7',
            ROOT / 'external/rex-deps/uam-2d147aaaa27b1ad0f9b390eff515609af9fe24a3']
flags = ['-std=gnu++23', '-O2', '-D__SWITCH__', '-fPIE', '-ffunction-sections', '-fdata-sections',
         '-DSPDLOG_FMT_EXTERNAL', '-DSPDLOG_COMPILED_LIB', '-DFMT_HEADER_ONLY',
         '-march=armv8-a+crc+crypto', '-mtune=cortex-a57', '-mtp=soft',
         *['-I' + str(p) for p in includes], '-isystem', 'C:/devkitPro/libnx/include']
sources = [GPU/(n+'.cpp') for n in ('geometria', 'destinos', 'dibujos', 'texturas')]
sources += [GPU / (n + '.cpp') if n in ('nucleo', 'compilador', 'glsl') else SDK / ('src/ui/deko3d/' + n + '.cpp') for n in ('nucleo', 'compilador', 'glsl', 'cache_dksh')]
sources += [GPU / (n + '.cpp') for n in ('presenter_switch', 'presentador_switch', 'ufc3_gpu', 'ufc3_shaders', 'ds_shader_library')]
sources += [GPU / 'presenter_checks.cpp']
# Generated graphics adapters deliberately use local headers; include them in
# this cache identity rather than invalidating the entire kernel runtime.
headers = hashlib.sha256()
headers.update((GPU/'frame_batch.inc').read_bytes())
headers.update((GPU/'manual_vfetch.inc').read_bytes())
headers.update((GPU/'packed_vertices.inc').read_bytes())
headers.update((GPU/'geometry_pmull.inc').read_bytes())
headers.update((GPU/'language_choice.inc').read_bytes())
headers.update((GPU/'shader_metadata.inc').read_bytes())
headers.update((GPU/'async_present.inc').read_bytes())
headers.update((GPU/'idle_paint.inc').read_bytes())
headers.update((GPU/'render_capture.inc').read_bytes())
headers.update((GPU/'material_capture.inc').read_bytes())
headers.update((GPU/'fps_counter.inc').read_bytes())
headers.update((GPU/'overlay_state.inc').read_bytes())
headers.update((GPU/'video_config.inc').read_bytes())
headers.update((GPU/'display_interval.inc').read_bytes())
for path in sorted(GPU.rglob('*.h')): headers.update(path.read_bytes())
for path in sorted(GPU.rglob('*.inc')):
    headers.update(path.relative_to(GPU).as_posix().encode() + b'\0')
    headers.update(path.read_bytes())
def compile_one(source):
    obj = OUT / (source.stem + '.o')
    log = obj.with_suffix('.log')
    key = hashlib.sha256(source.read_bytes() + headers.digest() + json.dumps(flags).encode()).hexdigest()
    if source.stem in ('dibujos','destinos'):
        key = hashlib.sha256(key.encode() + (GPU / 'overlay_state.inc').read_bytes() + (GPU / 'video_config.inc').read_bytes()).hexdigest()
    if source.stem == 'destinos':
        for part in ('tile_owner_fast.inc','overlay_geometry.inc','overlay_draw.inc','overlay_shaders.inc','fsr_pass.inc','fsr_rcas_source.inc','fsr_shaders.inc','video_config.inc'):
            key = hashlib.sha256(key.encode() + (GPU / part).read_bytes()).hexdigest()
    if source.stem == 'dibujos':
        for part in ('uniform_alpha.inc','uniform_alpha_programs.inc','ui_canvas.inc'):
            key = hashlib.sha256(key.encode() + (GPU / part).read_bytes()).hexdigest()
        key = hashlib.sha256(key.encode() + (GPU / 'frame_pipeline.inc').read_bytes()).hexdigest()
        key = hashlib.sha256(key.encode() + (GPU / 'manual_vfetch.inc').read_bytes() + (GPU / 'texture_quality.inc').read_bytes()).hexdigest()
        key = hashlib.sha256(key.encode() + (GPU / 'performance_profile.inc').read_bytes()).hexdigest()
        key = hashlib.sha256(key.encode() + (GPU / 'instanced_fetch.inc').read_bytes() + (GPU / 'instance_packet_plan.inc').read_bytes() + (GPU / 'packet_upload_cache.inc').read_bytes()).hexdigest()
        key = hashlib.sha256(key.encode() + (GPU / 'precompiled_instances.inc').read_bytes()).hexdigest()
        key = hashlib.sha256(key.encode() + (GPU / 'precompiled_variants.inc').read_bytes()).hexdigest()
    if source.stem == 'compilador':
        key = hashlib.sha256(key.encode() + (GPU / 'compiler_wait.inc').read_bytes()).hexdigest()
    if source.stem == 'texturas':
        key = hashlib.sha256(key.encode() + (GPU / 'texture_fetch_policy.inc').read_bytes()).hexdigest()
    if source.stem in ('destinos','texturas'):
        key = hashlib.sha256(key.encode() + (GPU / 'packed_color.inc').read_bytes()).hexdigest()
    if source.stem in ('destinos','dibujos','ufc3_gpu'):
        key = hashlib.sha256(key.encode() + (GPU / 'render_capture.inc').read_bytes()).hexdigest()
    if source.stem == 'destinos':
        key = hashlib.sha256(key.encode() + (GPU / 'capture_file.inc').read_bytes()).hexdigest()
        key = hashlib.sha256(key.encode() + (GPU / 'resolve_clear.inc').read_bytes()).hexdigest()
        key = hashlib.sha256(key.encode() + (GPU / 'resolve_cache.inc').read_bytes()).hexdigest()
    if source.stem == 'ufc3_gpu':
        key = hashlib.sha256(key.encode() + (GPU / 'pm4_constant_block.inc').read_bytes()).hexdigest()
        key = hashlib.sha256(key.encode() + (GPU / 'shader_reload.inc').read_bytes()).hexdigest()
    if source.stem in ('ufc3_gpu','ufc3_shaders'):
        key = hashlib.sha256(key.encode() + (GPU / 'shader_state.inc').read_bytes()).hexdigest()
    if source.stem == 'ufc3_gpu':
        key = hashlib.sha256(key.encode() + (GPU / 'me_init_packet.inc').read_bytes()).hexdigest()
    if source.stem == 'ufc3_gpu':
        key = hashlib.sha256(key.encode() + (GPU / 'render_service_checks.inc').read_bytes()).hexdigest()
    if source.stem in ('ufc3_gpu', 'ufc3_shaders'):
        key = hashlib.sha256(key.encode() + (GPU / 'bootstrap_packets.inc').read_bytes()).hexdigest()
    if source.stem == 'ufc3_shaders':
        key = hashlib.sha256(key.encode() + (GPU / 'driver_initializer.inc').read_bytes()).hexdigest()
    stamp = obj.with_suffix('.key')
    code = 0
    if not (obj.exists() and stamp.exists() and stamp.read_text() == key):
        with log.open('w') as stream:
            code = subprocess.run(['C:/devkitPro/devkitA64/bin/aarch64-none-elf-g++.exe', *flags,
                                   '-c', str(source), '-o', str(obj)], stdout=stream, stderr=subprocess.STDOUT).returncode
        if not code: stamp.write_text(key)
    row = {'source': source.relative_to(ROOT).as_posix(), 'returncode': code, 'log': log.relative_to(ROOT).as_posix()}
    if not code:
        data = obj.read_bytes()
        assert data[:6] == b'\x7fELF\x02\x01' and struct.unpack_from('<H', data, 18)[0] == 183
        row.update(object=obj.relative_to(ROOT).as_posix(), bytes=len(data), sha256=hashlib.sha256(data).hexdigest())
    print(json.dumps(row), flush=True)
    return row
with concurrent.futures.ThreadPoolExecutor(max_workers=3) as pool:
    rows = list(pool.map(compile_one, sources))
report = {'result': 'COMPILE_PASS' if all(not r['returncode'] for r in rows) else 'FAIL',
          'architecture': 'AArch64', 'units': rows, 'linked_to_runtime': False, 'hardware_frame_rendered': False}
if report['result'] == 'COMPILE_PASS':
    archive = OUT / 'libufc3-graphics.a'
    if archive.exists(): archive.unlink()
    subprocess.run(['C:/devkitPro/devkitA64/bin/aarch64-none-elf-ar.exe', 'rcs', str(archive),
                    *[str(ROOT / r['object']) for r in rows]], check=True)
    report['archive'] = {'file': archive.relative_to(ROOT).as_posix(), 'sha256': hashlib.sha256(archive.read_bytes()).hexdigest()}
(ROOT / 'reports/graphics-native-runtime.json').write_text(json.dumps(report, indent=2))
raise SystemExit(0 if report['result'] == 'COMPILE_PASS' else 1)
