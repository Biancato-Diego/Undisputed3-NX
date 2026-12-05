"""Map the actual XEX import ordinals to SDK names and source candidates.

This is an inventory, not proof that a service is complete or usable on Horizon.
"""
import collections
import json
import re
from pathlib import Path

root = Path(__file__).resolve().parent
sdk = root / 'external/rexglue-source/rexglue-sdk-0.10.0'
reference = json.loads((root / 'reports/title-module-reference.json').read_text(encoding='utf-8'))
sources = collections.defaultdict(list)
stubs = collections.defaultdict(list)
for path in (sdk / 'src/kernel').rglob('*.cpp'):
    text = path.read_text(encoding='utf-8')
    for name in re.findall(r'REX_EXPORT\(__imp__(\w+)\s*,|REX_HOOK_RAW\(__imp__(\w+)\)', text):
        sources[next(value for value in name if value)].append(path.relative_to(sdk).as_posix())
    for name in re.findall(r'REX_EXPORT_STUB(?:_RETURN)?\(__imp__(\w+)', text):
        stubs[name].append(path.relative_to(sdk).as_posix())
rows = []
for lib in reference['libraries']:
    module = lib['name'].split('.')[0]
    text = (sdk / f'src/kernel/{module}/export_table.inc').read_text(encoding='utf-8')
    exports = {int(ordinal, 16): (name, kind) for ordinal, name, kind in re.findall(
        r'XE_EXPORT\(\w+,\s*(0x[0-9A-Fa-f]+),\s*(\w+),\s*(kFunction|kVariable)\)', text)}
    for entry in lib['imports']:
        name, kind = exports.get(entry['ordinal'], ('UNKNOWN', 'unknown'))
        expected = 'kFunction' if entry['thunk_address'] else 'kVariable'
        if kind != expected: raise SystemExit(f'Import type mismatch: {lib["name"]}:{entry["ordinal"]} {name}')
        rows.append(dict(entry, library=lib['name'], name=name, type=kind,
                         sdk_source_candidates=sources.get(name, []), sdk_stub_declarations=stubs.get(name, [])))
report = {'imports': rows, 'total': len(rows), 'functions': sum(row['type'] == 'kFunction' for row in rows),
          'variables': sum(row['type'] == 'kVariable' for row in rows),
          'functions_with_stub_declaration': [row['name'] for row in rows if row['sdk_stub_declarations']],
          'imports_bound': False, 'game_entrypoint_executed': False,
          'limitations': 'SDK names and source candidates only. Declarations, including non-STUB exports, do not prove implementation completeness or Horizon support.'}
(root / 'reports/title-import-dependencies.json').write_text(json.dumps(report, indent=2), encoding='utf-8')
print(json.dumps({key: value for key, value in report.items() if key not in ('imports', 'limitations')}, indent=2))
