"""Validate the cross-build format; does not substitute for a console test."""
import hashlib
import json
import struct
from pathlib import Path

root = Path(__file__).resolve().parent
elf = (root / 'build/ufc3-diagnostic.elf').read_bytes()
nro_path = root / 'dist/switch/ufc3/ufc3-diagnostic.nro'
nro = nro_path.read_bytes()
if elf[:6] != b'\x7fELF\x02\x01':
    raise SystemExit('Expected little-endian ELF64')
if struct.unpack_from('<HH', elf, 16) != (3, 183):
    raise SystemExit('Expected position-independent AArch64 ELF')
if nro[16:20] != b'NRO0':
    raise SystemExit('Missing NRO0 signature')
image_size = struct.unpack_from('<I', nro, 24)[0]
segments = {}
for name, offset in [('text', 32), ('rodata', 40), ('data', 48)]:
    start, size = struct.unpack_from('<II', nro, offset)
    if start + size > image_size or start % 4096:
        raise SystemExit(f'Invalid {name} segment')
    segments[name] = {'offset': start, 'size': size}
if nro[image_size:image_size + 4] != b'ASET':
    raise SystemExit('Missing asset header')
nacp_offset, nacp_size = struct.unpack_from('<QQ', nro, image_size + 24)
if nacp_size != 0x4000 or image_size + nacp_offset + nacp_size > len(nro):
    raise SystemExit('Invalid NACP extent')
title = nro[image_size + nacp_offset:][:512].split(b'\0')[0].decode('utf-8')
if 'Diagnostico' not in title:
    raise SystemExit('Incorrect application title')
result = {
    'artifact': str(nro_path.relative_to(root)),
    'architecture': 'AArch64 / Cortex-A57',
    'kind': 'Horizon homebrew diagnostic; not playable UFC3',
    'bytes': len(nro),
    'sha256': hashlib.sha256(nro).hexdigest(),
    'title': title,
    'segments': segments,
    'format_validation': 'passed',
    'tested_on_switch': False,
    'game_boot_tested': False,
    'performance_measured': False,
}
(root / 'reports').mkdir(exist_ok=True)
(root / 'reports/build-verification.json').write_text(json.dumps(result, indent=2), encoding='utf-8')
print(json.dumps(result, indent=2))
