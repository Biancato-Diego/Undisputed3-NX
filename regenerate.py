"""Regenerate local PPC sources from the user's known UFC3 executable."""
import hashlib
import subprocess
import tomllib
from pathlib import Path

root = Path(__file__).resolve().parent
manifest = root / 'game/ufc3_manifest.toml'
config = tomllib.loads(manifest.read_text(encoding='utf-8'))
xex = (manifest.parent / config['entrypoint']['file_path']).resolve()
expected = '39fb34cb7c42526469e85e2a1068a34eeddcb82abcd85e0937fc35b8b363d8e8'
if hashlib.sha256(xex.read_bytes()).hexdigest() != expected:
    raise SystemExit('XEX differs from the version analyzed for ufc3_functions.toml')
generator = root / 'external/rexglue-win/win-amd64/bin/rexglue.exe'
log = root / 'reports/codegen-console.txt'
with log.open('w', encoding='utf-8') as stream:
    run = subprocess.Popen([str(generator), 'codegen', str(manifest)], stdout=subprocess.PIPE,
                           stderr=subprocess.STDOUT, text=True, encoding='utf-8', errors='replace')
    for line in run.stdout:
        print(line, end='', flush=True)
        stream.write(line)
        stream.flush()
    status = run.wait()
text = log.read_text(encoding='utf-8')
generated = root / 'game/generated/default'
# v0.10.0 can report validation failure with a zero process exit status.
if status or 'Failed:' in text or 'Analysis failed' in text or not (generated / 'ufc3_pch.h').exists():
    raise SystemExit('Code generation did not complete; see reports/codegen-console.txt')
for path in generated.glob('*_recomp.*.cpp'):
    content = path.read_text(encoding='utf-8')
    if 'Unresolved branch from' in content or '// ERROR:' in content:
        raise SystemExit(f'Generated control flow is incomplete: {path.name}')
print('Generated local game sources:', generated)
