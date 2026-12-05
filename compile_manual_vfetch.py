"""Rebuild only computed-index vertex shaders; preserve other library entries."""
from pathlib import Path
import concurrent.futures
import hashlib
import json
import re
import shutil
import subprocess

ROOT = Path(__file__).resolve().parent
WORK = ROOT / 'build/graphics/manual-vfetch-0.72'
GPU = ROOT / 'game/ports/switch/graphics'
SDK = ROOT / 'external/rex-deps/rexglue-sdk-nx-678f3ff20ef4229b2653410da7e8328973b2f081'
CROSS = ROOT / 'external/rex-deps/SPIRV-Cross-f11ba9f0b21ba8fc15153d50a2a1ae31ab1cf8f7'


def sha(p): return hashlib.sha256(p.read_bytes()).hexdigest()
def run(args, log):
    with log.open('w', encoding='utf-8') as stream:
        subprocess.run([str(a) for a in args], stdout=stream, stderr=subprocess.STDOUT, check=True)


def adapt(text):
    ordinals = sorted({int(k) for k in re.findall(r'dsVfetch\((\d+),', text)})
    assert 0 < len(ordinals) <= 16 and max(ordinals) < 32
    text = text.replace('struct DsBloqueLecturas { uint4 v[16]; };', 'struct DsBloqueLecturas { uint4 v[32]; };')
    start = text.index('[[vk::binding(0, 5)]] ByteAddressBuffer g_VerticesB0;')
    end = text.index('// Kept small on purpose:', start)
    declarations = []
    for binding, k in enumerate(ordinals):
        name = f'g_vf{96 + k}'
        declarations.append(f'[[vk::binding({binding}, 5)]] ByteAddressBuffer {name};')
        # Per-word checks avoid crossing the final vertex's valid buffer range.
        declarations.append(f'''uint4 dsRead{k}(uint address) {{
    uint size; {name}.GetDimensions(size);
    if (size < 4 || address > size - 4) return uint4(0,0,0,0);
    return uint4({name}.Load(address),
        size - address >= 8 ? {name}.Load(address + 4) : 0,
        size - address >= 12 ? {name}.Load(address + 8) : 0,
        size - address >= 16 ? {name}.Load(address + 12) : 0);
}}''')
    text = text[:start] + '\n'.join(declarations) + '\n\n' + text[end:]
    start = text.index('    uint b = d.x & 0xFF;')
    end = text.index('    // 32-bit floats', start)
    replacement = '    uint formato = (d.x >> 8) & 0x3F;\n    uint4 w = uint4(0,0,0,0);\n'
    replacement += '\n'.join(f'    {"if" if i == 0 else "else if"} (k == {k}) w = dsRead{k}(direccion);'
                             for i, k in enumerate(ordinals)) + '\n'
    text = text[:start] + replacement + text[end:]
    anchor = '    else if (formato == 25)'
    assert text.count(anchor) == 1
    text = text.replace(anchor, '''    else if (formato == 16)  { v = w.xxxx >> uint4(0, 11, 22, 0); bits = uint4(11, 11, 10, 32); n = 3; }
    else if (formato == 17)  { v = w.xxxx >> uint4(0, 10, 21, 0); bits = uint4(10, 11, 11, 32); n = 3; }
''' + anchor)
    assert 'g_VerticesB' not in text and 'uint4 v[32]' in text
    return text, ordinals


def build_host():
    host = WORK / 'host'; host.mkdir(exist_ok=True)
    exe = host / 'spirv-to-deko-glsl.exe'
    sources = [ROOT / 'runtime/tools/spirv_to_deko_glsl.cpp', GPU / 'glsl.cpp']
    sources += [CROSS / (n + '.cpp') for n in ('spirv_cross', 'spirv_parser', 'spirv_cross_parsed_ir', 'spirv_cfg', 'spirv_glsl')]
    cmd = ['C:/BuildTools/VC/Tools/Llvm/x64/bin/clang-cl.exe', '/nologo', '/std:c++latest', '/O2', '/EHsc', '/MD', '/utf-8',
           '/DNOMINMAX', '/D_CRT_SECURE_NO_WARNINGS', '/I' + str(SDK / 'include'), '/I' + str(CROSS),
           *map(str, sources), '/Fe:' + str(exe)]
    batch = host / 'build.cmd'
    batch.write_text('@echo off\ncd /d "%~dp0"\ncall "C:/BuildTools/VC/Auxiliary/Build/vcvars64.bat" >nul\n' + subprocess.list2cmdline(cmd) + '\nexit /b %errorlevel%\n')
    if not exe.exists() or max(p.stat().st_mtime for p in sources) > exe.stat().st_mtime:
        run(['cmd.exe', '/d', '/c', batch], host / 'build.log')
    return exe


def main():
    WORK.mkdir(parents=True, exist_ok=True)
    for d in ('containers', 'spirv', 'hlsl', 'dksh'): (WORK / d).mkdir(exist_ok=True)
    snapshot = ROOT / 'reports/graphics-shader-compilation-0.71.json'
    if not snapshot.exists(): shutil.copyfile(ROOT / 'reports/graphics-shader-compilation.json', snapshot)
    upstream = json.loads(snapshot.read_text())
    assert sha(ROOT / upstream['library']['file']) == upstream['library']['sha256']
    report = json.loads(snapshot.read_text())
    eligible = [r for r in report['shaders'] if r['status'] == 'validated_spirv']
    changes = []
    for row in eligible:
        source = ROOT / row['file']
        assert sha(source) == row['spirv_sha256']
        hlsl = ROOT / upstream['work'] / 'hlsl' / (source.stem + '.hlsl')
        destination = WORK / 'spirv' / source.name
        shutil.copyfile(ROOT / row['container'], WORK / 'containers' / Path(row['container']).name)
        if 'g_VerticesB0' in hlsl.read_text(encoding='utf-8'):
            adapted, ordinals = adapt(hlsl.read_text(encoding='utf-8'))
            path = WORK / 'hlsl' / hlsl.name; path.write_text(adapted, encoding='utf-8')
            changes.append((row, path, destination, ordinals))
        else: shutil.copyfile(source, destination)
        row['file'] = destination.relative_to(ROOT).as_posix()
    assert len(changes) == 13 and len(eligible) == 535
    exe = build_host()
    dxc = ROOT / 'external/rex-deps/dxc-1.9.2609/bin/x64/dxc.exe'
    validator = ROOT / 'external/rex-deps/spirv-tools-20261116-134749/install/bin/spirv-val.exe'
    uam = Path('C:/devkitPro/tools/bin/uam.exe')
    def compile_one(item):
        row, hlsl, spv, ordinals = item
        run([dxc, '-spirv', '-T', 'vs_6_6', '-E', 'main', '-HV', '2021', '-fspv-target-env=vulkan1.2',
             '-fvk-use-dx-layout', '-Werror=parameter-usage', '-Fo', spv, hlsl], hlsl.with_suffix('.dxc.log'))
        run([validator, '--target-env', 'vulkan1.2', '--scalar-block-layout', spv], hlsl.with_suffix('.validation.log'))
        glsl = WORK / 'dksh' / (spv.stem + '.glsl'); dksh = glsl.with_suffix('.dksh')
        run([exe, spv, glsl], glsl.with_suffix('.cross.log'))
        run([uam, '-s', 'vert', '-o', dksh, glsl], glsl.with_suffix('.uam.log'))
        assert dksh.read_bytes()[:4] == b'DKSH'
        row.update(spirv_sha256=sha(spv), spirv_bytes=spv.stat().st_size,
                   hlsl_sha256=sha(hlsl), manual_fetch_ordinals=ordinals)
        return dict(shader=spv.stem, ordinals=ordinals, spirv_sha256=sha(spv), dksh_sha256=sha(dksh),
                    spirv_validated=True, glsl_compiled=True, dksh_compiled=True)
    with concurrent.futures.ThreadPoolExecutor(max_workers=3) as pool:
        compiled = list(pool.map(compile_one, changes))
    library = WORK / 'ufc3_shaders.dslib'
    pending = WORK / 'ufc3_shaders.pending.dslib'
    if pending.exists(): pending.unlink()
    run([ROOT / 'build/graphics/host/pack-shaders.exe', WORK / 'containers', WORK / 'spirv', pending], WORK / 'pack.log')
    pending.replace(library)
    report['library'] = dict(file=library.relative_to(ROOT).as_posix(), bytes=library.stat().st_size, sha256=sha(library))
    report['work'] = WORK.relative_to(ROOT).as_posix()
    report['manual_fetch_compatibility'] = dict(version='0.72.0', shaders=compiled, unchanged_spirv=522,
        descriptor_count=32, encoded_slots=[96,127], hardware_render_verified=False)
    (ROOT / 'reports/graphics-shader-compilation.json').write_text(json.dumps(report, indent=2), encoding='utf-8')
    (ROOT / 'reports/manual-vfetch-shader-verification-0.72.json').write_text(json.dumps(dict(
        result='PASS', shaders=compiled, original_containers_preserved=535, unchanged_spirv=522,
        library=report['library'], runtime_gpu_execution=False), indent=2), encoding='utf-8')
    print(json.dumps(report['manual_fetch_compatibility'], indent=2))


if __name__ == '__main__': main()
