"""Compile extracted title shaders offline; report incomplete coverage explicitly.

Uses the pinned MIT XenosRecomp tools from the Dante reference project.
No title assets are downloaded or added to the redistributable runtime package.
"""
import argparse
import concurrent.futures
import hashlib
import json
from pathlib import Path
import re
import shutil
import struct
import subprocess

ROOT = Path(__file__).resolve().parent
REFERENCE = ROOT / 'external/rex-deps/dantes-inferno-nx-fad1e7e0202c98425a6dc6d267d22f06b53f47f2/shaders'


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def run_logged(command, log, **kwargs):
    with log.open('w', encoding='utf-8') as stream:
        return subprocess.run([str(x) for x in command], stdout=stream,
                              stderr=subprocess.STDOUT, **kwargs).returncode


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--dxc', type=Path, required=True)
    parser.add_argument('--validator', type=Path, required=True)
    parser.add_argument('--jobs', type=int, default=6)
    args = parser.parse_args()
    args.dxc = args.dxc.resolve(strict=True)
    args.validator = args.validator.resolve(strict=True)
    inventory = json.loads((ROOT / 'reports/graphics-shader-inventory.json').read_text())
    containers = ROOT / 'game/graphics-shaders/containers'
    for row in inventory['containers']:
        assert sha(ROOT / row['file']) == row['sha256'], row['file']
    build = ROOT / 'build/graphics'
    host = build / 'host'
    host.mkdir(parents=True, exist_ok=True)
    overlay = build / 'xenosrecomp-ufc3'
    overlay.mkdir(exist_ok=True)
    # The reference game's varying list omits NORMAL and FOG. UFC3 genuinely
    # declares these semantics in its container metadata; both stages must use
    # the same order so DXC assigns matching SPIR-V locations.
    text = (REFERENCE / 'XenosRecomp/shader_recompiler.cpp').read_text(encoding='utf-8')
    anchor = '    , { DeclUsage::Color, 5 }\n};'
    assert text.count(anchor) == 1
    text = text.replace(anchor, '    , { DeclUsage::Color, 5 }\n'
                        '    , { DeclUsage::Normal, 0 }\n'
                        '    , { DeclUsage::Fog, 0 }\n'
                        '    , { DeclUsage::Tangent, 0 }\n'
                        '    , { DeclUsage::Normal, 1 }\n'
                        '    , { DeclUsage::Normal, 2 }\n};')
    start = text.index('    int32_t remapLocation = -1;')
    end = text.index('    if (remapLocation >= 0)', start)
    text = text[:start] + '    const int32_t remapLocation = int32_t(fetchLocations.at(address));\n' + text[end:]
    anchor = '        for (uint32_t i = 0; i < vertexShader->vertexElementCount; i++)'
    assert text.count(anchor) == 1
    text = text.replace(anchor, '        std::map<std::pair<uint32_t, uint32_t>, uint32_t> inputLocations;\n' + anchor)
    start = text.index('            const char* usageType = USAGE_TYPES[uint32_t(vertexElement.usage)];')
    end = text.index('            vertexElements.emplace', start)
    text = text[:start] + '''            const auto semantic = std::make_pair(uint32_t(vertexElement.usage), uint32_t(vertexElement.usageIndex));
            const auto [location, first] = inputLocations.emplace(semantic, uint32_t(inputLocations.size()));
            if (location->second >= 16) throw std::runtime_error("More than 16 distinct vertex inputs");
            fetchLocations.emplace(uint32_t(vertexElement.address), location->second);
            if (first) {
                println("\\t[[vk::location({0})]] in {1} i{2}{3} : {4}{3},", location->second,
                        USAGE_TYPES[uint32_t(vertexElement.usage)], USAGE_VARIABLES[uint32_t(vertexElement.usage)],
                        uint32_t(vertexElement.usageIndex), USAGE_SEMANTICS[uint32_t(vertexElement.usage)]);
            }

''' + text[end:]
    header = overlay / 'shader_recompiler.h'
    header_text = (REFERENCE / 'XenosRecomp/shader_recompiler.h').read_text(encoding='utf-8')
    anchor = '    std::unordered_map<uint32_t, uint32_t> elementOrdinal;'
    assert header_text.count(anchor) == 1
    header_text = header_text.replace(anchor, anchor + '\n    std::unordered_map<uint32_t, uint32_t> fetchLocations;')
    if not header.exists() or header.read_text(encoding='utf-8') != header_text:
        header.write_text(header_text, encoding='utf-8')
    driver = overlay / 'ds_hlsl_ufc3.cpp'
    driver_text = (REFERENCE / 'ds_hlsl.cpp').read_text(encoding='utf-8').replace(
        '"XenosRecomp/shader_recompiler.h"', '"shader_recompiler.h"')
    if not driver.exists() or driver.read_text(encoding='utf-8') != driver_text:
        driver.write_text(driver_text, encoding='utf-8')
    patched = overlay / 'shader_recompiler.cpp'
    if not patched.exists() or patched.read_text(encoding='utf-8') != text:
        patched.write_text(text, encoding='utf-8')
    # Xenos provides 256 float4 constants per stage. The reference renderer's
    # 224-register PS block is insufficient for three UFC3 shader containers.
    common_text = (REFERENCE / 'XenosRecomp/shader_common.h').read_text(encoding='utf-8')
    assert common_text.count('NfsmwBloquePs { float4 v[224]; }') == 1
    common_text = common_text.replace('NfsmwBloquePs { float4 v[224]; }',
                                      'NfsmwBloquePs { float4 v[256]; }')
    common = overlay / 'shader_common_ufc3.h'
    if not common.exists() or common.read_text(encoding='utf-8') != common_text:
        common.write_text(common_text, encoding='utf-8')
    clang = Path('C:/BuildTools/VC/Tools/Llvm/x64/bin/clang-cl.exe')
    vcvars = Path('C:/BuildTools/VC/Auxiliary/Build/vcvars64.bat')
    include = ROOT / 'external/rexglue-win/win-amd64/include'
    flags = ['/nologo', '/std:c++latest', '/O2', '/EHsc', '/MD', '/utf-8',
             '/DNOMINMAX', '/D_CRT_SECURE_NO_WARNINGS', '/DFMT_HEADER_ONLY', '/DXXH_INLINE_ALL',
             '/I' + str(REFERENCE), '/I' + str(REFERENCE / 'XenosRecomp'), '/I' + str(include)]
    tools = {
        'xenos-to-hlsl': [driver, patched],
        'pack-shaders': [REFERENCE / 'ds_empaquetar.cpp', REFERENCE / 'ds_shader_library.cpp'],
    }
    for name, sources in tools.items():
        exe = host / (name + '.exe')
        inputs = sources + list((REFERENCE / 'XenosRecomp').glob('*.h')) + [REFERENCE / 'ds_shader_library.h', header]
        if not exe.exists() or max(x.stat().st_mtime for x in inputs) > exe.stat().st_mtime:
            command = [str(clang), *flags]
            if name == 'xenos-to-hlsl':
                command += ['/FI' + str(REFERENCE / 'XenosRecomp/pch_min.h')]
            command += [*(str(x) for x in sources), '/Fe:' + str(exe)]
            batch = host / ('build-' + name + '.cmd')
            batch.write_text('@echo off\ncd /d "%~dp0"\ncall "' + str(vcvars) + '" >nul\n' +
                             subprocess.list2cmdline(command) + '\nexit /b %errorlevel%\n')
            result = run_logged(['cmd.exe', '/d', '/c', batch], host / ('build-' + name + '.log'))
            if result:
                raise RuntimeError('Host shader tool compilation failed: ' + name)

    # A content-addressed folder permits reruns without mixing incompatible tool output.
    fingerprint = hashlib.sha256()
    for path in [host / 'xenos-to-hlsl.exe', args.dxc, args.dxc.with_name('dxcompiler.dll'), args.validator,
                 common, ROOT / 'shader_color_output.py', ROOT / 'shader_texture_result.py']:
        fingerprint.update(bytes.fromhex(sha(path)))
    for row in sorted(inventory['containers'], key=lambda r: r['file']):
        fingerprint.update(bytes.fromhex(row['sha256']))
    work = build / ('shaders-' + fingerprint.hexdigest()[:16])
    work.mkdir(exist_ok=True)
    hlsl = work / 'hlsl'
    translation_log = work / 'hlsl.log'
    translation_state = work / 'translation.json'
    if not translation_state.exists():
        if hlsl.exists() and any(hlsl.iterdir()):
            raise RuntimeError('Incomplete HLSL run present; preserve it and choose a fresh build folder')
        result = run_logged([host / 'xenos-to-hlsl.exe', containers, hlsl,
                             common, '--saltos-lineales'], translation_log)
        if result not in (0, 2):
            raise RuntimeError('Fatal shader translation failure; inspect ' + str(translation_log))
        translation_state.write_text(json.dumps({'returncode': result}))
    errors = {}
    for line in translation_log.read_text(encoding='utf-8', errors='replace').splitlines():
        match = re.match(r'\s*((?:vs|ps)_[0-9a-f]+)\.bin:\s*(.*)', line)
        if match:
            errors[match[1]] = match[2]
    spirv = work / 'spirv'
    logs = work / 'logs'
    eligible = work / 'validated-containers'
    for directory in (spirv, logs, eligible):
        directory.mkdir(exist_ok=True)

    def compile_one(row):
        name = Path(row['file']).stem
        source = hlsl / (name + '.hlsl')
        record = {'container': row['file'], 'stage': row['stage']}
        if not source.exists():
            return dict(record, status='translation_rejected', reason=errors.get(name, 'no HLSL emitted'))
        from compile_cubemap_shaders import size_cube_array
        original_hlsl=source.read_text(encoding='utf-8')
        corrected_hlsl,_=size_cube_array(original_hlsl)
        if row['stage'] == 'pixel' and re.search(r'SV_Target[0-3]', corrected_hlsl):
            from shader_color_output import patch as patch_color_output
            from shader_texture_result import patch as patch_texture_result
            corrected_hlsl = patch_texture_result(corrected_hlsl)
            corrected_hlsl = patch_color_output(corrected_hlsl)
        if corrected_hlsl!=original_hlsl:source.write_text(corrected_hlsl,encoding='utf-8')
        output = spirv / (name + '.spv')
        profile = 'vs_6_6' if row['stage'] == 'vertex' else 'ps_6_6'
        command = [args.dxc, '-spirv', '-T', profile, '-E', 'main', '-HV', '2021',
                   '-fspv-target-env=vulkan1.2', '-fvk-use-dx-layout', '-Werror=parameter-usage',
                   '-Fo', output, source]
        result = run_logged(command, logs / (name + '.dxc.log'))
        record.update(hlsl_sha256=sha(source), dxc_returncode=result)
        if result:
            return dict(record, status='compilation_rejected')
        data = output.read_bytes()
        if len(data) < 20 or len(data) % 4 or struct.unpack_from('<I', data)[0] != 0x07230203:
            return dict(record, status='invalid_spirv_header')
        result = run_logged([args.validator, '--target-env', 'vulkan1.2', '--scalar-block-layout', output],
                            logs / (name + '.val.log'))
        record['validator_returncode'] = result
        if result:
            return dict(record, status='validation_rejected')
        shutil.copyfile(ROOT / row['file'], eligible / (name + '.bin'))
        return dict(record, status='validated_spirv', file=output.relative_to(ROOT).as_posix(),
                    spirv_sha256=sha(output), spirv_bytes=len(data))

    with concurrent.futures.ThreadPoolExecutor(max_workers=max(1, min(args.jobs, 16))) as pool:
        results = list(pool.map(compile_one, inventory['containers']))
    counts = {status: sum(r['status'] == status for r in results) for status in sorted({r['status'] for r in results})}
    library = work / 'ufc3_shaders.dslib'
    library_info = None
    if counts.get('validated_spirv', 0):
        candidate = library.with_suffix('.candidate.dslib') if library.exists() else library
        if candidate.exists():
            raise RuntimeError('Incomplete packaging run exists: ' + str(candidate))
        result = run_logged([host / 'pack-shaders.exe', eligible, spirv, candidate], work / 'pack.log')
        if result:
            raise RuntimeError('Shader library packaging/lookup verification failed')
        if candidate != library:
            assert candidate.read_bytes() == library.read_bytes(), 'Non-deterministic shader library'
            candidate.unlink()
        library_info = {'file': library.relative_to(ROOT).as_posix(), 'sha256': sha(library),
                        'bytes': library.stat().st_size, 'all_packed_containers_lookup_verified': True}
    report = {'result': 'COMPLETE' if counts.get('validated_spirv') == len(results) else 'PARTIAL',
              'reference_revision': 'fad1e7e0202c98425a6dc6d267d22f06b53f47f2',
              'input_containers': len(results), 'counts': counts, 'work': work.relative_to(ROOT).as_posix(),
              'dxc': str(args.dxc), 'dxc_sha256': sha(args.dxc),
              'validator': str(args.validator), 'validator_sha256': sha(args.validator),
              'library': library_info, 'coverage_complete': counts.get('validated_spirv') == len(results),
              'compiled_to_switch_dksh': False, 'linked_to_runtime': False, 'hardware_frame_rendered': False,
              'ufc3_overlay': {'varyings_added': ['NORMAL0', 'FOG0', 'TANGENT0', 'NORMAL1', 'NORMAL2'], 'pixel_float4_registers': 256,
                               'vertex_attribute_locations': 'distinct semantic order, maximum 16',
                               'renderer_needs_ubicaciones_por_orden': True,
                               'renderer_pixel_constant_upload_needs_matching_size': True},
              'shaders': results}
    (ROOT / 'reports/graphics-shader-compilation.json').write_text(json.dumps(report, indent=2), encoding='utf-8')
    print(json.dumps({k: v for k, v in report.items() if k != 'shaders'}, indent=2))


if __name__ == '__main__':
    main()
