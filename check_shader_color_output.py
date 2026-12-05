"""Compile an isolated candidate; never replace the packaged shader library."""
from pathlib import Path
import concurrent.futures
import hashlib
import json
import re
import subprocess
from shader_color_output import patch, MARKER
from shader_texture_result import patch as patch_texture

ROOT = Path(__file__).resolve().parent
WORK = ROOT / 'build/graphics/color-output-candidate'


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def run(args, log):
    result = subprocess.run(list(map(str, args)), capture_output=True)
    log.write_bytes(result.stdout + result.stderr)
    assert result.returncode == 0, (args[0], log, result.returncode)


def main():
    report = json.loads((ROOT / 'reports/graphics-shader-compilation.json').read_text())
    library = ROOT / report['library']['file']
    before = sha(library)
    WORK.mkdir(parents=True, exist_ok=True)
    converter = ROOT / 'build/graphics/manual-vfetch-0.72/host/spirv-to-deko-glsl.exe'
    roots = [ROOT / 'build/graphics/cubemap-0.73/hlsl',
             ROOT / 'build/graphics/manual-vfetch-0.72/hlsl',
             ROOT / 'build/graphics/shaders-cb48fb72849eb3d3/hlsl']

    def one(row):
        stem = Path(row['file']).stem
        original = next(p / (stem + '.hlsl') for p in roots if (p / (stem + '.hlsl')).exists())
        text = original.read_text(encoding='utf-8')
        # Depth-only shaders have no color to scale.
        if not re.search(r'SV_Target[0-3]', text):
            return dict(shader=stem, skipped_depth_only=True)
        prepared = patch_texture(text)
        fixed = patch(prepared)
        assert patch(fixed) == fixed
        assert 'void ufc3_title_main(' in fixed
        assert prepared[prepared.index('{', prepared.index('void main')):] in fixed
        source = WORK / (stem + '.hlsl')
        source.write_text(fixed, encoding='utf-8')
        spirv = source.with_suffix('.spv')
        run([report['dxc'], '-spirv', '-T', 'ps_6_6', '-E', 'main', '-HV', '2021',
             '-fspv-target-env=vulkan1.2', '-fvk-use-dx-layout', '-Werror=parameter-usage',
             '-Fo', spirv, source], source.with_suffix('.dxc.log'))
        run([report['validator'], '--target-env', 'vulkan1.2', '--scalar-block-layout', spirv],
            source.with_suffix('.val.log'))
        glsl = source.with_suffix('.glsl')
        run([converter, spirv, glsl], source.with_suffix('.cross.log'))
        run(['C:/devkitPro/tools/bin/uam.exe', '-s', 'frag', '-o', source.with_suffix('.dksh'), glsl],
            source.with_suffix('.uam.log'))
        generated = glsl.read_text()
        assert 'g_UboCompartidas.v[31]' in generated
        return dict(shader=stem, original_hlsl_sha256=sha(original), candidate_sha256=sha(spirv),
                    target_scaling_reads_present=True, texture_result_abi_applied=True,
                    original_alu_and_control_flow_preserved=True)

    rows = [r for r in report['shaders'] if r['status'] == 'validated_spirv' and r['stage'] == 'pixel']
    with concurrent.futures.ThreadPoolExecutor(max_workers=6) as pool:
        results = list(pool.map(one, rows))
    assert before == sha(library) == report['library']['sha256']
    result = dict(result='PASS', candidate_only=True, release_created=False,
                  hardware_render_verified=False, current_library_unchanged=True,
                  shaders_checked=len(results), shaders=results)
    (ROOT / 'reports/shader-color-output-candidate.json').write_text(json.dumps(result, indent=2))
    print(json.dumps({k: v for k, v in result.items() if k != 'shaders'}, indent=2))


if __name__ == '__main__':
    main()
