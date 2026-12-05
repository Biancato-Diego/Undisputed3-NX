"""Check every object in the locally generated PPC archive is AArch64 ELF."""
import argparse
import hashlib
import json
import re
import struct
import subprocess
from pathlib import Path

root = Path(__file__).resolve().parent
parser = argparse.ArgumentParser()
parser.add_argument('--opt', choices=['0', '1', '2'], default='0')
parser.add_argument('--devkit', type=Path, default=Path('C:/devkitPro'))
args = parser.parse_args()
folder = root / ('build/cpu-O' + args.opt)
archive = folder / 'libufc3-ppc.a'
results = json.loads((root / ('reports/cpu-full-O' + args.opt + '.json')).read_text())
if not results or any(r['returncode'] for r in results):
    raise SystemExit('Full CPU compilation has failed or is incomplete')
members = 0
with archive.open('rb') as stream:
    if stream.read(8) != b'!<arch>\n':
        raise SystemExit('Invalid archive signature')
    while header := stream.read(60):
        if len(header) != 60 or header[-2:] != b'`\n':
            raise SystemExit('Invalid archive member header')
        size = int(header[48:58])
        name = header[:16].decode('ascii').strip()
        start = stream.tell()
        if name not in ('/', '//', '/SYM64/'):
            data = stream.read(20)
            if data[:6] != b'\x7fELF\x02\x01' or struct.unpack_from('<HH', data, 16) != (1, 183):
                raise SystemExit('Archive contains a non-AArch64 object')
            members += 1
        stream.seek(start + size + (size % 2))
if members != len(results):
    raise SystemExit('Archive member count differs from compilation report')
functions = set()
for source in (root / 'game/generated/default').glob('*_recomp.*.cpp'):
    functions.update(re.findall(r'DEFINE_REX_FUNC\((\w+)\)', source.read_text(encoding='utf-8')))
weak_aliases = set()
originals = set()
nm = args.devkit / 'devkitA64/bin/aarch64-none-elf-nm.exe'
run = subprocess.Popen([str(nm), '-g', '--defined-only', str(archive)],
                       stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
                       encoding='utf-8', errors='replace')
for line in run.stdout:
    fields = line.split()
    if len(fields) != 3:
        continue
    if fields[1] == 'W' and fields[2] in functions:
        weak_aliases.add(fields[2])
    if fields[1] == 'T' and fields[2].startswith('__imp__'):
        originals.add(fields[2][7:])
if run.wait() != 0:
    raise SystemExit(run.stderr.read())
missing_aliases = functions - weak_aliases
missing_originals = functions - originals
if missing_aliases or missing_originals:
    raise SystemExit(f'Missing aliases: {len(missing_aliases)}, missing originals: {len(missing_originals)}')
with archive.open('rb') as stream:
    digest = hashlib.file_digest(stream, 'sha256').hexdigest()
result = {'artifact': str(archive.relative_to(root)), 'bytes': archive.stat().st_size,
          'members': members, 'all_members_aarch64': True, 'optimization': args.opt,
          'original_game_functions': len(functions), 'weak_game_aliases_verified': len(weak_aliases),
          'sha256': digest, 'game_linked': False, 'game_boot_tested': False}
(root / 'reports/cpu-archive-verification.json').write_text(json.dumps(result, indent=2), encoding='utf-8')
print(json.dumps(result, indent=2))
