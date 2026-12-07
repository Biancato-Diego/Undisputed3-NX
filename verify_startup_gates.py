"""Verify API gate calls in AArch64 object relocations, not source spelling."""
import json
import struct
import hashlib
import re
from pathlib import Path

root = Path(__file__).resolve().parent
rows = json.loads((root / 'reports/kernel-core-compile.json').read_text(encoding='utf-8'))
checked, failures = [], []
gated_game_overrides = []
excluded_original_units = []
original_units = {
    'game/generated/startup-callbacks/ufc3_callback_recomp.cpp': 'startup-callback-codegen.json',
    'game/generated/startup-callbacks/ufc3_audio_callbacks.cpp': 'audio-callback-codegen.json',
    'game/generated/startup-callbacks/ufc3_font_callbacks.cpp': 'font-callback-codegen.json',
    'game/generated/startup-callbacks/ufc3_media_callbacks.cpp': 'media-callback-codegen.json',
    'game/generated/startup-callbacks/ufc3_scene_callbacks.cpp': 'scene-callback-codegen.json',
    'game/generated/startup-callbacks/ufc3_fight_callbacks.cpp': 'fight-callback-codegen.json',
    'game/generated/startup-callbacks/ufc3_virtual_callbacks.cpp': 'virtual-callback-codegen.json',
}
for row in rows:
    path = root / 'build/kernel-core' / (Path(row['source']).stem + '.o')
    data = path.read_bytes()
    if data[:6] != b'\x7fELF\x02\x01' or struct.unpack_from('<H', data, 18)[0] != 183:
        raise SystemExit('Expected AArch64 ELF object: ' + str(path))
    source = Path(row['source']).as_posix()
    if source in original_units:
        reference = json.loads((root / 'reports' / original_units[source]).read_text(encoding='utf-8'))
        if (reference['source'] != source or reference['changed_baseline_bodies'] or
                not reference['ppc_abi_header_unchanged'] or
                reference['source_sha256'] != hashlib.sha256((root / row['source']).read_bytes()).hexdigest()):
            raise SystemExit('Unverified original callback source cannot be excluded from API gates')
        excluded_original_units.append(row['source'])
        continue
    shoff = struct.unpack_from('<Q', data, 40)[0]
    shentsize, shnum = struct.unpack_from('<HH', data, 58)
    sections = [struct.unpack_from('<IIQQQQIIQQ', data, shoff+i*shentsize) for i in range(shnum)]
    for symtab_index, symtab in enumerate(sections):
        if symtab[1] != 2: continue
        strings = sections[symtab[6]]
        names = data[strings[4]:strings[4]+strings[5]]
        symbols = []
        for offset in range(symtab[4], symtab[4]+symtab[5], symtab[9]):
            name, info, other, section, value, size = struct.unpack_from('<IBBHQQ', data, offset)
            end = names.find(b'\0', name)
            symbols.append((names[name:end].decode('utf-8', errors='replace'), info, section, value, size))
        calls = {}
        for rela in sections:
            if rela[1] != 4 or rela[6] != symtab_index: continue
            for offset in range(rela[4], rela[4]+rela[5], rela[9]):
                address, info, addend = struct.unpack_from('<QQq', data, offset)
                target = symbols[info >> 32][0]
                if 'RequireSupportedGuestImport' in target or 'UnsupportedGuestImport' in target:
                    calls.setdefault(rela[7], []).append(address)
        for name, info, section, value, size in symbols:
            if (re.fullmatch(r'sub_[0-9A-Fa-f]{8}',name) and (info & 15)==2 and section and
                    any(value <= address < value+size for address in calls.get(section, []))):
                gated_game_overrides.append({'source':row['source'],'symbol':name})
            if not name.startswith('__imp__') or (info & 15) != 2 or section == 0: continue
            if (info >> 4) not in (1, 2): continue
            item = {'source': row['source'], 'symbol': name, 'bytes': size}
            if not any(value <= address < value+size for address in calls.get(section, [])):
                failures.append(item)
            else: checked.append(item)
if not checked: raise SystemExit('No compiled SDK import gates were found')
report = {'architecture': 'AArch64', 'guarded_api_implementations': len(checked),
          'checked': checked, 'unguarded': failures, 'result': 'FAIL' if failures else 'PASS',
          'scope': 'Compiled SDK API wrappers and weak stopping fallbacks; original PPC game bodies are intentionally excluded.'}
report['excluded_verified_original_units'] = excluded_original_units
report['game_overrides_accidentally_gated'] = gated_game_overrides
if gated_game_overrides:report['result']='FAIL'
(root / 'reports/startup-gate-verification.json').write_text(json.dumps(report, indent=2), encoding='utf-8')
print(f'Compiled import gate verification: {len(checked)} guarded, {len(failures)} unguarded')
if failures: raise SystemExit('Unguarded SDK API implementation remains; no startup NRO may be emitted')
if gated_game_overrides:raise SystemExit('Original game overrides were incorrectly wrapped in SDK import gates: '+str(gated_game_overrides))
