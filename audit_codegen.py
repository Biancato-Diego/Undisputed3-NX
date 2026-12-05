"""Record codegen completeness without embedding game code in the report."""
import hashlib
import json
import re
from pathlib import Path

root = Path(__file__).resolve().parent
folder = root / 'game/generated/default'
units = sorted(folder.glob('*_recomp.*.cpp'))
if not units:
    raise SystemExit('No generated game code')
functions = set()
errors = []
for file in units:
    text = file.read_text(encoding='utf-8')
    names = re.findall(r'DEFINE_REX_FUNC\((\w+)\)', text)
    if functions.intersection(names):
        errors.append('duplicate function definitions: ' + file.name)
    functions.update(names)
    if '// ERROR:' in text or 'Unresolved branch from' in text:
        errors.append('incomplete control flow: ' + file.name)
mapping = (folder / 'ufc3_init.cpp').read_text(encoding='utf-8')
entry_match = re.search(r'\{\s*0x823C7E68,\s*(\w+)\s*\}', mapping)
entry = entry_match.group(1) if entry_match else None
if entry is None or entry not in functions:
    errors.append('XEX entrypoint missing')
report = {
    'xex_sha256': '39fb34cb7c42526469e85e2a1068a34eeddcb82abcd85e0937fc35b8b363d8e8',
    'sdk': '0.10.0', 'title_id': '5451087D',
    'recomp_units': len(units), 'functions': len(functions),
    'generated_bytes': sum(p.stat().st_size for p in folder.iterdir() if p.is_file()),
    'entrypoint_present': entry in functions,
    'entrypoint_symbol': entry,
    'control_flow_errors': errors,
    'game_boot_tested': False,
    'manifest_sha256': hashlib.sha256((root / 'game/ufc3_manifest.toml').read_bytes()).hexdigest(),
    'function_config_sha256': hashlib.sha256((root / 'game/ufc3_functions.toml').read_bytes()).hexdigest(),
}
(root / 'reports/codegen-verification.json').write_text(json.dumps(report, indent=2), encoding='utf-8')
print(json.dumps(report, indent=2))
raise SystemExit(bool(errors))
