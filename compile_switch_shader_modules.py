"""Convert validated title SPIR-V to offline deko3d modules using installed uam.

This is a compiler/coverage check, not a game render test or a runtime cache.
The SDK's patched uam identity must be honored when integrating its cache.
"""
import argparse
import concurrent.futures
import hashlib
import json
from pathlib import Path
import subprocess

ROOT = Path(__file__).resolve().parent


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--jobs', type=int, default=4)
    args = parser.parse_args()
    sdk = ROOT / 'external/rex-deps/rexglue-sdk-nx-678f3ff20ef4229b2653410da7e8328973b2f081'
    cross = ROOT / 'external/rex-deps/SPIRV-Cross-f11ba9f0b21ba8fc15153d50a2a1ae31ab1cf8f7'
    host = ROOT / 'build/graphics/host'
    host.mkdir(parents=True, exist_ok=True)
    clang = Path('C:/BuildTools/VC/Tools/Llvm/x64/bin/clang-cl.exe')
    vcvars = Path('C:/BuildTools/VC/Auxiliary/Build/vcvars64.bat')
    exe = host / 'spirv-to-deko-glsl.exe'
    sources = [ROOT / 'runtime/tools/spirv_to_deko_glsl.cpp', ROOT / 'game/ports/switch/graphics/glsl.cpp']
    sources += [cross / (name + '.cpp') for name in
                ('spirv_cross', 'spirv_parser', 'spirv_cross_parsed_ir', 'spirv_cfg', 'spirv_glsl')]
    if not exe.exists() or max(x.stat().st_mtime for x in sources) > exe.stat().st_mtime:
        command = [str(clang), '/nologo', '/std:c++latest', '/O2', '/EHsc', '/MD', '/utf-8',
                   '/DNOMINMAX', '/D_CRT_SECURE_NO_WARNINGS', '/I' + str(sdk / 'include'),
                   '/I' + str(cross), *(str(x) for x in sources), '/Fe:' + str(exe)]
        batch = host / 'build-spirv-to-deko-glsl.cmd'
        batch.write_text('@echo off\ncd /d "%~dp0"\ncall "' + str(vcvars) + '" >nul\n' +
                         subprocess.list2cmdline(command) + '\nexit /b %errorlevel%\n')
        with (host / 'build-spirv-to-deko-glsl.log').open('w') as log:
            subprocess.run(['cmd.exe', '/d', '/c', str(batch)], stdout=log, stderr=subprocess.STDOUT, check=True)
    upstream = json.loads((ROOT / 'reports/graphics-shader-compilation.json').read_text())
    uam = Path('C:/devkitPro/tools/bin/uam.exe')
    version = subprocess.check_output([str(uam), '--version'], text=True).strip()
    fingerprint = hashlib.sha256((sha(exe) + sha(uam) + sha(ROOT / upstream['library']['file'])).encode()).hexdigest()[:16]
    output = ROOT / 'build/graphics' / ('dksh-' + fingerprint)
    output.mkdir(exist_ok=True)

    def run(command, log):
        with log.open('w', encoding='utf-8') as stream:
            try:
                return subprocess.run([str(x) for x in command], stdout=stream, stderr=subprocess.STDOUT,
                                      timeout=45).returncode
            except subprocess.TimeoutExpired:
                return 'timeout_45s'

    def compile_one(shader):
        source = ROOT / shader['file']
        assert sha(source) == shader['spirv_sha256']
        name = source.stem
        glsl = output / (name + '.glsl')
        dksh = output / (name + '.dksh')
        row = {'shader': shader['container'], 'stage': shader['stage']}
        result = run([exe, source, glsl], output / (name + '.glsl.log'))
        if result:
            return dict(row, status='glsl_rejected', returncode=result)
        row.update(glsl_sha256=sha(glsl), glsl=glsl.relative_to(ROOT).as_posix())
        stage = 'vert' if shader['stage'] == 'vertex' else 'frag'
        result = run([uam, '-s', stage, '-o', dksh, glsl], output / (name + '.uam.log'))
        if result:
            return dict(row, status='uam_rejected', returncode=result)
        data = dksh.read_bytes()
        if len(data) < 32 or data[:4] != b'DKSH':
            return dict(row, status='invalid_module_header')
        return dict(row, status='dksh_compiled', dksh=dksh.relative_to(ROOT).as_posix(),
                    dksh_sha256=sha(dksh), dksh_bytes=len(data))

    eligible = [row for row in upstream['shaders'] if row['status'] == 'validated_spirv']
    with concurrent.futures.ThreadPoolExecutor(max_workers=max(1, min(args.jobs, 8))) as pool:
        rows = list(pool.map(compile_one, eligible))
    counts = {status: sum(r['status'] == status for r in rows) for status in sorted({r['status'] for r in rows})}
    report = {'result': 'PARTIAL' if counts.get('dksh_compiled', 0) != upstream['input_containers'] else 'ALL_INPUTS_COMPILED',
              'input_containers': upstream['input_containers'], 'validated_spirv_inputs': len(eligible),
              'counts': counts, 'work': output.relative_to(ROOT).as_posix(),
              'uam_version': version, 'uam_sha256': sha(uam), 'uam_variant': 'installed devkitPro; not SDK patched uam',
              'sdk_graphics_revision': '678f3ff20ef4229b2653410da7e8328973b2f081',
              'spirv_cross_revision': 'f11ba9f0b21ba8fc15153d50a2a1ae31ab1cf8f7',
              'specialization_value': 768, 'all_runtime_variants_covered': False,
              'runtime_cache_generated': False, 'linked_to_runtime': False, 'hardware_frame_rendered': False,
              'shaders': rows}
    (ROOT / 'reports/graphics-switch-modules.json').write_text(json.dumps(report, indent=2), encoding='utf-8')
    print(json.dumps({k: v for k, v in report.items() if k != 'shaders'}, indent=2))


if __name__ == '__main__':
    main()
