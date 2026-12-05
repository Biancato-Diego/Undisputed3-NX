"""Independently check the offline shader artifacts and their provenance chain."""
import hashlib
import json
from pathlib import Path
import struct

ROOT = Path(__file__).resolve().parent


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


inventory = json.loads((ROOT / 'reports/graphics-shader-inventory.json').read_text())
spirv = json.loads((ROOT / 'reports/graphics-shader-compilation.json').read_text())
modules = json.loads((ROOT / 'reports/graphics-switch-modules.json').read_text())
originals = {row['file']: row for row in inventory['containers']}
assert len(originals) == inventory['unique_containers'] == spirv['input_containers'] == modules['input_containers']
assert len(spirv['shaders']) == len(originals)
assert {r['container'] for r in spirv['shaders']} == set(originals)
validated = {r['container']: r for r in spirv['shaders'] if r['status'] == 'validated_spirv'}
assert {r['shader'] for r in modules['shaders']} == set(validated)
for name, row in originals.items():
    assert digest(ROOT / name) == row['sha256']
for name, row in validated.items():
    path = ROOT / row['file']
    data = path.read_bytes()
    assert digest(path) == row['spirv_sha256'] and len(data) == row['spirv_bytes']
    words = struct.unpack('<' + 'I' * (len(data) // 4), data)
    assert words[0] == 0x07230203
    # The independently read entry-point model must agree with the original
    # container's stage, rather than just trusting its output filename.
    at, models = 5, []
    while at < len(words):
        n, op = words[at] >> 16, words[at] & 0xFFFF
        assert n and at + n <= len(words)
        if op == 15:
            models.append(words[at + 1])
        at += n
    assert models == [0 if originals[name]['stage'] == 'vertex' else 4]
total_bytes = 0
native = 0
for row in modules['shaders']:
    if row['status'] != 'dksh_compiled':
        continue
    path = ROOT / row['dksh']
    data = path.read_bytes()
    assert digest(path) == row['dksh_sha256'] and len(data) == row['dksh_bytes']
    magic, header, control, code, programs, count = struct.unpack_from('<6I', data)
    assert magic == 0x48534B44 and header == 24 and control % 256 == 0 and code % 256 == 0
    assert control + code == len(data) and count == 1 and header <= programs and programs + 64 <= control
    stage, entry, registers, constants_offset, constants_size = struct.unpack_from('<5I', data, programs)
    assert stage == (0 if row['stage'] == 'vertex' else 1)
    assert entry < code and 0 < registers <= 255
    assert constants_offset + constants_size <= code
    total_bytes += len(data)
    native += 1
assert native == modules['counts']['dksh_compiled']
assert not modules['linked_to_runtime'] and not modules['hardware_frame_rendered']
assert not modules['runtime_cache_generated'] and not modules['all_runtime_variants_covered']
library = ROOT / spirv['library']['file']
assert digest(library) == spirv['library']['sha256']
result = {'result': 'PASS', 'input_containers': len(originals), 'validated_spirv': len(validated),
          'native_switch_modules': native, 'module_bytes': total_bytes,
          'stages_sizes_entrypoints_and_hashes_verified': True,
          'compile_coverage_complete': native == len(originals), 'game_render_test': 'PENDING',
          'runtime_cache_generated': False, 'runtime_integration': 'PENDING'}
(ROOT / 'reports/graphics-artifact-verification.json').write_text(json.dumps(result, indent=2))
print(json.dumps(result, indent=2))
