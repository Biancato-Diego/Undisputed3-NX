"""Recover missing original callbacks with ReXGlue and verify the CPU baseline."""
import argparse
import hashlib
import json
import re
import struct
import subprocess
import tomllib
from pathlib import Path

root = Path(__file__).resolve().parent
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('--audio', action='store_true', help='recover the Wwise vtable reached in 0.31')
audio = parser.parse_args().audio
baseline = root / 'game/generated/default'
output = root / 'game/generated/startup-callbacks'
work = root / ('game/audio-codegen-0.36' if audio else 'game/startup-codegen-0.14')
candidate = root / ('game/generated/audio-analysis-0.36' if audio else 'game/generated/startup-analysis-0.14')
source_path = output / ('ufc3_audio_callbacks.cpp' if audio else 'ufc3_callback_recomp.cpp')
table_path = output / 'ufc3_audio_callback_table.h'
reference_path = root / ('reports/audio-callback-codegen.json' if audio else 'reports/startup-callback-codegen.json')
generator = root / 'external/rexglue-win/win-amd64/bin/rexglue.exe'
config_path = root / 'game/ufc3_manifest.toml'
config = tomllib.loads(config_path.read_text(encoding='utf-8'))
xex = (config_path.parent / config['entrypoint']['file_path']).resolve()
xex_hash = hashlib.sha256(xex.read_bytes()).hexdigest()
if xex_hash != '39fb34cb7c42526469e85e2a1068a34eeddcb82abcd85e0937fc35b8b363d8e8':
    raise SystemExit('Unexpected XEX; callback recovery is specific to this build')
image = (root / 'game/local-image/ufc3-image.bin').read_bytes()
image_hash = hashlib.sha256(image).hexdigest()
if audio and image_hash != 'fedb383041aaeedd6c7c1a251375c19a5e0e3263b0dc295230b66b4acdeb5296':
    raise SystemExit('Unexpected decoded image for the original audio vtable')
mapping_text = (baseline / 'ufc3_init.cpp').read_text(encoding='utf-8')
mapped = {int(m[1], 16): m[2] for m in re.finditer(r'\{\s*0x([\dA-Fa-f]+),\s*(\w+)\s*\}', mapping_text)}
# Bounds come from the original iterator routines sub_823C9588 and
# sub_823C94A8. End pointers are exclusive; null/-1 sentinels are skipped.
ranges = [('c_init', 0x83264600, 0x8326460C),
          ('cpp_init', 0x83264610, 0x8326BB48),
          ('late_c_init', 0x8326BB4C, 0x8326BB5C)]
expected_missing = {0x831820A8}
if audio:
    # sub_8300E498 calls through object->vtable + 0x68. The observed target
    # occurs at 8217E030 in the image, within the table ending at 8217E03C.
    ranges = [('wwise', 0x8217DFC8, 0x8217E03C),
              ('wwise_device_1', 0x8217DC68, 0x8217DCDC),
              ('wwise_device_2', 0x8217DD88, 0x8217DDFC),
              ('wwise_device_3', 0x8217DF28, 0x8217DF9C)]
    if struct.unpack_from('>I', image, 0x8217E030 - 0x82000000)[0] != 0x8300EC08:
        raise SystemExit('Original audio stop target no longer matches the vtable slot')
    if struct.unpack_from('>I', image, 0x8217E03C - 0x82000000)[0]:
        raise SystemExit('Original audio table end changed')
    for name, begin, end in ranges[1:]:
        if struct.unpack_from('>I', image, begin + 0x68 - 0x82000000)[0] != 0x83008868:
            raise SystemExit(f'Original audio device target changed: {name}')
    expected_missing = {0x83008830, 0x83008848, 0x83008850, 0x83008858, 0x83008860,
                        0x8300EBE0, 0x8300EBE8, 0x8300EBF8, 0x8300EC00, 0x8300EC08,
                        0x8300EFA8, 0x8300EFB0, 0x8300EFB8, 0x8300EFC0, 0x8300EFC8}
    expected_missing.update({0x83008838, 0x83008868, 0x830088C0})
slots, missing = [], set()
for name, begin, end in ranges:
    for address in range(begin, end, 4):
        target = struct.unpack_from('>I', image, address - 0x82000000)[0]
        if not audio and target in (0, 0xFFFFFFFF): continue
        if target % 4 or not 0x82220000 <= target < 0x8325CDB0:
            raise SystemExit(f'Invalid callback target {target:08X} at {address:08X}')
        slots.append({'range': name, 'slot': address, 'target': target})
        if target not in mapped: missing.add(target)
if missing != expected_missing:
    raise SystemExit(f'Callback coverage changed; review before generating: {missing}')
work.mkdir(parents=True, exist_ok=True)
output.mkdir(parents=True, exist_ok=True)
seeds = (root / 'game/ufc3_functions.toml').read_text(encoding='utf-8')
seeds += ('\n# Missing original functions in the Wwise vtables reached in hardware logs 0.31 and 0.35.\n'
          if audio else '\n# Missing original CRT callback reached in hardware log 0.13.\n')
seeds += ''.join(f'0x{address:08X} = {{}}\n' for address in sorted(missing))
(work / 'functions.toml').write_text(seeds, encoding='utf-8')
manifest = work / 'ufc3_manifest.toml'
manifest.write_text('[project]\nname = "ufc3"\nsdk_version = "0.10.0"\n'
                    + 'game_root = ' + json.dumps(xex.parent.as_posix()) + '\n\n[entrypoint]\n'
                    + 'file_path = ' + json.dumps(xex.as_posix()) + '\n'
                    + f'out_directory_path = "../generated/{candidate.name}"\n'
                    + 'includes = ["functions.toml"]\n', encoding='utf-8')
digest = hashlib.sha256(manifest.read_bytes() + seeds.encode() + bytes.fromhex(xex_hash))
digest.update(generator.read_bytes())
if audio:
    digest.update(bytes.fromhex(image_hash))
    digest.update(Path(__file__).read_bytes())
for path in sorted(baseline.iterdir()):
    if path.suffix in ('.h', '.cpp'):
        digest.update(path.name.encode()); digest.update(path.read_bytes())
fingerprint = digest.hexdigest()
if reference_path.is_file() and source_path.is_file():
    previous = json.loads(reference_path.read_text(encoding='utf-8'))
    if (previous.get('input_sha256') == fingerprint and
            previous.get('source_sha256') == hashlib.sha256(source_path.read_bytes()).hexdigest() and
            (not audio or (table_path.is_file() and
             previous.get('table_sha256') == hashlib.sha256(table_path.read_bytes()).hexdigest()))):
        print(f'Verified original callback sources reused: {len(missing)} functions', flush=True)
        raise SystemExit(0)
log = reference_path.with_suffix('.log')
command = [str(generator), 'codegen', str(manifest)]
if not audio:
    command.append('--ignore-stamp')
with log.open('w', encoding='utf-8') as stream:
    result = subprocess.run(command, stdout=stream, stderr=subprocess.STDOUT,
                            encoding='utf-8', errors='replace')
text = log.read_text(encoding='utf-8')
if result.returncode or 'Failed:' in text or 'Analysis failed' in text or not (candidate / 'ufc3_pch.h').is_file():
    raise SystemExit(f'Callback codegen failed; inspect {log}')
if (candidate / 'ufc3_pch.h').read_bytes() != (baseline / 'ufc3_pch.h').read_bytes():
    raise SystemExit('Callback recovery changed the PPC ABI header; isolated supplement is unsafe')

def functions(folder, capture_new=False):
    hashes, bodies = {}, {}
    for path in folder.glob('ufc3_recomp.*.cpp'):
        text = path.read_text(encoding='utf-8')
        if '// ERROR:' in text or 'Unresolved branch from' in text:
            raise SystemExit('Unresolved generated control flow: ' + str(path))
        matches = list(re.finditer(r'DEFINE_REX_FUNC\((\w+)\) \{', text))
        for i, match in enumerate(matches):
            body = text[match.start():matches[i+1].start() if i+1 < len(matches) else len(text)].strip()
            name = match[1]
            if name in hashes: raise SystemExit('Duplicate original function: ' + name)
            hashes[name] = hashlib.sha256(re.sub(r'\s+', '', body).encode()).hexdigest()
            if capture_new and name not in baseline_hashes: bodies[name] = body
    return hashes, bodies

baseline_hashes, _ = functions(baseline)
candidate_hashes, new_bodies = functions(candidate, True)
changed = [name for name, value in baseline_hashes.items() if candidate_hashes.get(name) != value]
if changed: raise SystemExit(f'Recovery changed {len(changed)} proven bodies: {changed[:10]}')
expected = {f'sub_{address:08X}' for address in missing}
if set(new_bodies) != expected:
    raise SystemExit(f'Unexpected newly discovered functions: {set(new_bodies) - expected}')
body = '\n\n'.join(new_bodies[name] for name in sorted(new_bodies))
direct_calls = set(re.findall(r'\b(\w+)\(ctx, base\);', body))
if direct_calls - (set(mapped.values()) | expected):
    raise SystemExit(f'Unresolved direct dependencies: {direct_calls - (set(mapped.values()) | expected)}')
declarations = ''.join(f'DECLARE_REX_FUNC({name});\n' for name in sorted(direct_calls))
source_path.write_text(f'// Exact original bodies recovered by ReXGlue; see {reference_path.name}.\n'
                       + '#include "ufc3_pch.h"\n\n' + declarations + ('\n' if declarations else '')
                       + body + '\n', encoding='utf-8')
callbacks = [{'address': address, 'name': f'sub_{address:08X}'} for address in sorted(missing)]
report = {'xex_sha256': xex_hash, 'input_sha256': fingerprint,
          'source': source_path.relative_to(root).as_posix(),
          'source_sha256': hashlib.sha256(source_path.read_bytes()).hexdigest(),
          'callbacks': callbacks, 'baseline_functions': len(baseline_hashes),
          'new_functions': len(new_bodies), 'changed_baseline_bodies': changed,
          'ppc_abi_header_unchanged': True, 'active_callback_slots': len(slots),
          'callback_slots': slots, 'baseline_table_mappings': len(mapped),
          'candidate_functions': len(candidate_hashes), 'hardware_tested': False}
if audio:
    declarations = ''.join(f'DECLARE_REX_FUNC({row["name"]});\n' for row in callbacks)
    table_path.write_text('// Original Wwise vtable and recovered entries; generated by prepare_startup_callbacks.py.\n'
                          '#pragma once\n#include "ufc3_pch.h"\n\n' + declarations
                          + '\nnamespace ufc3::nx {\n'
                          'inline constexpr struct { uint32_t target; PPCFunc* body; } kRecoveredAudioCallbacks[] = {\n'
                          + ''.join(f'    {{0x{row["address"]:08X}, &__imp__{row["name"]}}},\n' for row in callbacks)
                          + '};\ninline constexpr struct { uint32_t slot; uint32_t target; } kAudioVtable[] = {\n'
                          + ''.join(f'    {{0x{row["slot"]:08X}, 0x{row["target"]:08X}}},\n' for row in slots)
                          + '};\n}\n', encoding='utf-8')
    report.update(image_sha256=image_hash, observed_lr=0x8300E9D0, observed_target=0x8300EC08,
                  device_observed_lr=0x83008D20, device_observed_target=0x83008868,
                  vtable_ranges=[{'name': name, 'begin': begin, 'end': end} for name, begin, end in ranges],
                  vtable_base=ranges[0][1], direct_calls=sorted(direct_calls),
                  table=table_path.relative_to(root).as_posix(),
                  table_sha256=hashlib.sha256(table_path.read_bytes()).hexdigest())
reference_path.write_text(json.dumps(report, indent=2), encoding='utf-8')
print(f'Recovered {len(new_bodies)} original callbacks; {len(slots)} slots covered; no baseline bodies changed', flush=True)
