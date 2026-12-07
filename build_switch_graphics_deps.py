"""Build the pinned SPIRV-Cross and patched uam libraries for the native GPU backend."""
import hashlib
import json
from pathlib import Path
import subprocess
import concurrent.futures
import re
import struct

ROOT = Path(__file__).resolve().parent
base = ROOT / 'external/rex-deps'
uam = base / 'uam-2d147aaaa27b1ad0f9b390eff515609af9fe24a3'
cross = base / 'SPIRV-Cross-f11ba9f0b21ba8fc15153d50a2a1ae31ab1cf8f7'
work = ROOT / 'build/graphics/native-deps'
work.mkdir(parents=True, exist_ok=True)
# Invoke the cross compiler directly. The Windows Ninja subprocess pipe can
# stall in CMake's ABI probe here; this uses the same committed source lists.
uam_sources = [uam / p for p in [
    'source/compiler_iface.cpp', 'source/glsl_frontend.cpp', 'source/mini-os.c',
    'source/tgsi_support.cpp', 'uam_api.cpp', 'generated/glsl/glsl_parser.cpp',
    'generated/glsl/glsl_lexer.cpp', 'generated/glsl/glcpp/glcpp-parse.c',
    'generated/glsl/glcpp/glcpp-lex.c', 'mesa-imported/glsl/glcpp/pp.c']]
for sub in ('codegen', 'tgsi', 'util', 'cso_cache', 'glsl', 'compiler', 'program', 'state_tracker', 'main'):
    meson = (uam / 'mesa-imported' / sub / 'meson.build').read_text()
    for block in re.findall(r'files\(([^)]*)\)', meson, re.S):
        uam_sources += [uam / 'mesa-imported' / sub / n for n in re.findall(r"'([^']+)'", block)]
groups = {
    'uamlib': uam_sources,
    'spirv-cross-core': [cross / (n + '.cpp') for n in ('spirv_cross', 'spirv_parser', 'spirv_cross_parsed_ir', 'spirv_cfg')],
    'spirv-cross-glsl': [cross / 'spirv_glsl.cpp'],
}
common = ['-O2', '-fPIE', '-ffunction-sections', '-fdata-sections', '-march=armv8-a+crc+crypto',
          '-mtune=cortex-a57', '-mtp=soft', '-D__SWITCH__', '-DNDEBUG', '-isystem', 'C:/devkitPro/libnx/include']
includes = [uam, uam / 'source', uam / 'mesa-imported', uam / 'generated',
            uam / 'generated/glsl', uam / 'generated/glsl/glcpp']
def compile_one(item):
    group, src = item
    directory = work / group
    directory.mkdir(parents=True, exist_ok=True)
    obj = directory / (src.stem + '-' + hashlib.sha256(str(src).encode()).hexdigest()[:8] + '.o')
    flags = list(common)
    if group == 'uamlib':
        flags += ['-std=c99' if src.suffix == '.c' else '-std=c++11', '-w', '-DDESKTOP', '-D_USE_MATH_DEFINES',
                  '-D_GNU_SOURCE', '-DHAVE_POSIX_MEMALIGN', '-DPACKAGE_STRING="uam 1.1.0"']
        flags += ['-I' + str(p) for p in includes]
    else:
        flags += ['-std=c++11', '-I' + str(cross)]
    compiler = 'gcc' if src.suffix == '.c' else 'g++'
    command = [f'C:/devkitPro/devkitA64/bin/aarch64-none-elf-{compiler}.exe', *flags, '-c', str(src), '-o', str(obj)]
    key = hashlib.sha256(src.read_bytes() + json.dumps(command).encode()).hexdigest()
    stamp = obj.with_suffix('.key')
    if not (obj.exists() and stamp.exists() and stamp.read_text() == key):
        with obj.with_suffix('.log').open('w') as log:
            subprocess.run(command, stdout=log, stderr=subprocess.STDOUT, check=True)
        stamp.write_text(key)
    data = obj.read_bytes()
    assert data[:6] == b'\x7fELF\x02\x01' and struct.unpack_from('<H', data, 18)[0] == 183
    return group, obj
with concurrent.futures.ThreadPoolExecutor(max_workers=3) as pool:
    compiled = list(pool.map(compile_one, [(g, p) for g, paths in groups.items() for p in paths]))
report = {'result': 'PASS', 'architecture': 'AArch64', 'libraries': [], 'linked_to_runtime': False}
for group in groups:
    archive = work / ('lib' + group + '.a')
    objects = [str(obj) for g, obj in compiled if g == group]
    if archive.exists(): archive.unlink()
    subprocess.run(['C:/devkitPro/devkitA64/bin/aarch64-none-elf-ar.exe', 'rcs', str(archive), *objects], check=True)
    if group == 'uamlib':
        # SDL's linked EGL archive also carries Mesa, from a different release.
        # Give uam's private Mesa/codegen globals their own symbol namespace;
        # allowing duplicate definitions would mix incompatible IR classes.
        bin_dir = Path('C:/devkitPro/devkitA64/bin')
        symbols = subprocess.check_output([str(bin_dir / 'aarch64-none-elf-nm.exe'), '-g', '--defined-only', str(archive)], text=True)
        names = sorted({line.split()[-1] for line in symbols.splitlines()
                        if len(line.split()) == 3 and line.split()[1] in 'TDBRVCWS'})
        demangled = subprocess.check_output([str(bin_dir / 'aarch64-none-elf-c++filt.exe')],
                                           input='\n'.join(names) + '\n', text=True).splitlines()
        renames = []
        for name, demangle in zip(names, demangled, strict=True):
            if 'uam::' in demangle or name.startswith(('DW.ref.', '__cxa', '__gxx', '_Unwind')): continue
            is_standard = any(n in demangle for n in ('std::', '__gnu_cxx::', '__cxxabiv1::'))
            has_mesa_type = any(n in demangle for n in ('glsl_type', 'ir_', 'nv50_ir::', 'exec_node', 'exec_list'))
            if is_standard and not has_mesa_type: continue
            renames.append((name, 'ufc3_uam_' + name))
        mapping = work / 'uam-private-symbols.txt'
        mapping.write_text(''.join(a + ' ' + b + '\n' for a, b in renames))
        isolated = work / 'libufc3-uam-isolated.a'
        subprocess.run([str(bin_dir / 'aarch64-none-elf-objcopy.exe'), '--redefine-syms=' + str(mapping),
                        str(archive), str(isolated)], check=True)
        report['uam_private_symbols_renamed'] = len(renames)
        report['uam_public_api_preserved'] = True
        archive = isolated
    data = archive.read_bytes()
    report['libraries'].append({'file': archive.relative_to(ROOT).as_posix(), 'units': len(objects),
                              'bytes': len(data), 'sha256': hashlib.sha256(data).hexdigest()})
(ROOT / 'reports/graphics-native-dependencies.json').write_text(json.dumps(report, indent=2))
print(json.dumps(report, indent=2))
raise SystemExit(0)
