"""Package the verified local homebrew; never copy the full XEX/DAT tree."""
import hashlib
import json
import shutil
import zipfile
from pathlib import Path

root = Path(__file__).resolve().parent
dist = root / 'runtime-dist'
report = json.loads((root / 'reports/runtime-build.json').read_text(encoding='utf-8'))
nro = root / report['artifact']
if hashlib.sha256(nro.read_bytes()).hexdigest() != report['sha256']:
    raise SystemExit('NRO does not match the successful build report')
if report.get('format_validation') != 'passed': raise SystemExit('Unverified build')
rows = json.loads((root / report.get('compile_report', 'reports/runtime-compile.json')).read_text(encoding='utf-8'))
if len(rows) != report['runtime_units'] or any(row['returncode'] for row in rows):
    raise SystemExit('Compilation report does not describe a complete successful build')
if report.get('npc_profile_one_shot'):
    (dist/'switch/ufc3/npc_profile.flag').write_bytes(b'')
if report.get('gpu_profile_pack_flag',False):
    (dist/'switch/ufc3/gpu_profile.flag').write_bytes(b'')
elif (dist/'switch/ufc3/gpu_profile.flag').exists():
    (dist/'switch/ufc3/gpu_profile.flag').unlink()
if report.get('cpu_profile_one_shot'):
    (dist/'switch/ufc3/cpu_profile.flag').write_bytes(b'')
licenses = dist / 'LICENSES'
licenses.mkdir(parents=True, exist_ok=True)
source = root / 'external/rexglue-source/rexglue-sdk-0.10.0'
notices = {
    'ReXGlue-Xenia.txt': source / 'LICENSE',
    'CLI11.txt': root / 'external/rex-deps/cli11/LICENSE',
    'spdlog.txt': root / 'external/rex-deps/spdlog/LICENSE',
}
for name in ['libnx-LICENSE', 'fmt-LICENSE', 'GCC-COPYING.RUNTIME', 'GCC-COPYING3', 'newlib-COPYING', 'disruptorplus-LICENSE']:
    notices[name + '.txt'] = root / 'external/runtime-licenses' / name
if report.get('audio_output_integrated'):
    from prepare_switch_audio import codec
    notices.update({'SDL2-Zlib.txt': root / 'external/runtime-licenses/SDL2-LICENSE',
                    'Mesa-LICENSE.html': root / 'external/runtime-licenses/Mesa-LICENSE.html',
                    'libdrm-nouveau-MIT.txt': root / 'external/runtime-licenses/libdrm-nouveau-LICENSE',
                    'FFmpeg-LGPL-2.1.txt': codec / 'COPYING.LGPLv2.1',
                    'FFmpeg-Source.txt': root / 'runtime/FFmpeg-Source.txt'})
if report.get('graphics_backend_integrated'):
    deps = root / 'external/rex-deps'
    graphics = root / 'game/ports/switch/graphics'
    notices.update({
        'Graphics-reference-GPL-3.0.txt': graphics / 'LICENSE-reference-GPL-3.0.txt',
        'Shader-library-MIT.txt': graphics / 'LICENSE-shader-library-MIT.txt',
        'ReXGlue-NX-BSD.txt': deps / 'rexglue-sdk-nx-678f3ff20ef4229b2653410da7e8328973b2f081/LICENSE',
        'uam-Zlib-Mesa-MIT.txt': deps / 'uam-2d147aaaa27b1ad0f9b390eff515609af9fe24a3/LICENSE',
        'SPIRV-Cross-Apache-2.0.txt': deps / 'SPIRV-Cross-f11ba9f0b21ba8fc15153d50a2a1ae31ab1cf8f7/LICENSE',
        'Graphics-Source.txt': root / 'runtime/Graphics-Source.txt',
        'MW3-GPL-3.0.txt': root / 'external/performance-references/mw3-nx/LICENSE',
        'MW3-PMULL-source.inc': root / 'game/ports/switch/graphics/geometry_pmull.inc',
        'Performance-References.txt': root / 'runtime/Performance-References.txt',
        'AMD-FSR-MIT.txt': root / 'external/fidelityfx-fsr/license.txt',
        'AMD-FFX-portability-MIT.txt': root / 'external/fidelityfx-fsr/ffx_a.h',
    })
for name, path in notices.items():
    if not path.is_file(): raise SystemExit('Missing dependency notice: ' + str(path))
    shutil.copyfile(path, licenses / name)
# Retain the additional copyright notices embedded in these SDK sources.
for name, path in {
    'AES-public-domain.txt': source / 'thirdparty/crypto/rijndael-alg-fst.h',
    'SHA256-zlib.txt': source / 'thirdparty/crypto/sha256.h',
    'VIXL-BSD.txt': source / 'src/core/exception_handler.cpp',
    'SIMDe-MIT.txt': root / 'external/rexglue-win/win-amd64/include/simde/simde-common.h',
    'utf8cpp.txt': root / 'external/rexglue-win/win-amd64/include/utf8cpp/utf8/core.h',
}.items():
    text = path.read_text(encoding='utf-8')
    if name == 'VIXL-BSD.txt': text = text[:text.index('bool IsArm64LoadPrefetchStore')]
    elif '/*' in text[:100]: text = text[:text.index('*/') + 2]
    else: text = text[:text.index('#pragma once')]
    (licenses / name).write_text(text, encoding='utf-8')
shutil.copyfile(root / report.get('readme_source', 'runtime/LEIA-ME.txt'), dist / 'LEIA-ME.txt')
(dist / 'BUILD-INFO.json').write_text(json.dumps(report, indent=2), encoding='utf-8')
flag=dist/'switch/ufc3/video540.flag'
flag.parent.mkdir(parents=True,exist_ok=True)
flag.write_text('FSR1 experimental 960x540 guest canvas, 1280x720 output. Remove for720p.\n')
files = [nro, dist / 'LEIA-ME.txt', dist / 'BUILD-INFO.json']
if tuple(map(int,report['version'].split('.')[:2])) < (0,106):
    files.append(flag)
files += [licenses / name for name in notices]
files += [licenses / name for name in ['AES-public-domain.txt', 'SHA256-zlib.txt', 'VIXL-BSD.txt', 'SIMDe-MIT.txt', 'utf8cpp.txt']]
if report.get('graphics_backend_integrated'):
    header = Path('C:/devkitPro/libnx/include/deko3d.h').read_text()
    (licenses / 'deko3d-Zlib.txt').write_text(header[:header.index('*/') + 2])
    files.append(licenses / 'deko3d-Zlib.txt')
    shaders = json.loads((root / 'reports/graphics-shader-compilation.json').read_text())['library']
    original = root / shaders['file']
    if hashlib.sha256(original.read_bytes()).hexdigest() != shaders['sha256']:
        raise SystemExit('Translated shader library differs from the verified local compilation')
    target = dist / 'switch/ufc3/ufc3_shaders.dslib'
    shutil.copyfile(original, target)
    files.append(target)
    bootstrap = json.loads((root / 'reports/graphics-bootstrap-shaders.json').read_text(encoding='utf-8'))
    original = root / bootstrap['library']
    if bootstrap['result'] != 'PASS' or hashlib.sha256(original.read_bytes()).hexdigest() != bootstrap['sha256']:
        raise SystemExit('Unverified bootstrap shader library')
    target = dist / 'switch/ufc3/ufc3_bootstrap_shaders.dslib'
    shutil.copyfile(original, target)
    files.append(target)
if report.get('npc_profile_one_shot'):
    files.append(dist/'switch/ufc3/npc_profile.flag')
if report.get('gpu_profile_pack_flag',False):
    files.append(dist/'switch/ufc3/gpu_profile.flag')
if report.get('cpu_profile_one_shot'):
    files.append(dist/'switch/ufc3/cpu_profile.flag')
version = report['version'].removesuffix('.0')
package = root / ('ufc3-switch-runtime-' + version + '.zip')
with zipfile.ZipFile(package, 'w', zipfile.ZIP_DEFLATED, compresslevel=9) as archive:
    for path in files: archive.write(path, path.relative_to(dist).as_posix())
with zipfile.ZipFile(package) as archive:
    if archive.testzip() is not None: raise SystemExit('ZIP integrity failure')
    if set(archive.namelist()) != {path.relative_to(dist).as_posix() for path in files}:
        raise SystemExit('Unexpected package contents')
    if hashlib.sha256(archive.read('switch/ufc3/ufc3-runtime.nro')).hexdigest() != report['sha256']:
        raise SystemExit('Packaged NRO differs from verified build')
result = {'package': package.name, 'bytes': package.stat().st_size,
          'sha256': hashlib.sha256(package.read_bytes()).hexdigest(),
          'nro_sha256': report['sha256'], 'file_count': len(files),
          'zip_integrity': 'passed', 'includes_game_data': bool(report.get('graphics_backend_integrated')),
          'includes_locally_translated_shaders': bool(report.get('graphics_backend_integrated')),
          'intended_distribution': 'local user build; not a public game distribution',
          'contains_recompiled_game_code': report.get('contains_recompiled_game_code', False),
          'includes_raw_game_assets': bool(report.get('graphics_backend_integrated')),
          'includes_original_shader_containers_inside_library': bool(report.get('graphics_backend_integrated')),
          'includes_complete_xex_or_dat_tree': False}
(root / 'reports/runtime-package.json').write_text(json.dumps(result, indent=2), encoding='utf-8')
print(json.dumps(result, indent=2))
