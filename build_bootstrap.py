"""Link a Horizon NRO to real UFC3-generated code and the native alias arena."""
import argparse
import hashlib
import json
import os
import struct
import subprocess
import sys
from pathlib import Path

root = Path(__file__).resolve().parent
parser = argparse.ArgumentParser()
parser.add_argument('--devkit', type=Path, default=Path('C:/devkitPro'))
args = parser.parse_args()
dk = args.devkit
sdk = root / 'external/rexglue-win/win-amd64'
out = root / 'build/bootstrap'
dist = root / 'bootstrap-dist/switch/ufc3'
out.mkdir(parents=True, exist_ok=True)
dist.mkdir(parents=True, exist_ok=True)
subprocess.run([sys.executable, str(root / 'prepare_sdk.py')], check=True)
env = os.environ.copy()
env['DEVKITPRO'] = dk.as_posix()
compiler = str(dk / 'devkitA64/bin/aarch64-none-elf-g++.exe')
arch = ['-march=armv8-a+crc+crypto', '-mtune=cortex-a57', '-mtp=soft', '-fPIE']
flags = [compiler, *arch, '-std=gnu++23', '-O2', '-DNDEBUG', '-D__SWITCH__',
         '-ffunction-sections', '-fdata-sections', '-Wall', '-Wextra', '-Werror',
         '-I' + str(root / 'sdk-overlay'), '-I' + str(root / 'include'),
         '-I' + str(root / 'game/ports/switch'), '-isystem', str(sdk / 'include'),
         '-isystem', str(dk / 'libnx/include')]
objects = []
for source in [root / 'bootstrap/main.cpp', root / 'game/ports/switch/alias_arena_switch.cpp']:
    obj = out / (source.stem + '.o')
    command = flags + ['-c', str(source), '-o', str(obj)]
    with (out / (source.stem + '.log')).open('w', encoding='utf-8') as log:
        run = subprocess.run(command, stdout=log, stderr=subprocess.STDOUT, env=env)
    if run.returncode:
        raise SystemExit((out / (source.stem + '.log')).read_text(encoding='utf-8', errors='replace'))
    objects.append(str(obj))
archive = root / 'build/cpu-O0/libufc3-ppc.a'
if not archive.exists():
    raise SystemExit('Compile the local UFC3 PPC archive first')
elf = out / 'ufc3-bootstrap.elf'
link = [compiler, *arch, '-specs=' + str(dk / 'libnx/switch.specs'), *objects,
        str(archive), '-L' + str(dk / 'libnx/lib'), '-lnx',
        '-Wl,-Map,' + str(out / 'ufc3-bootstrap.map'), '-o', str(elf)]
with (out / 'link.log').open('w', encoding='utf-8') as log:
    run = subprocess.run(link, stdout=log, stderr=subprocess.STDOUT, env=env)
if run.returncode:
    raise SystemExit((out / 'link.log').read_text(encoding='utf-8', errors='replace')[-12000:])
nacp = out / 'ufc3-bootstrap.nacp'
subprocess.run([str(dk / 'tools/bin/nacptool.exe'), '--create', 'UFC3 - Runtime Bootstrap',
                'UFC3 Switch port study', '0.2.0', str(nacp)], check=True, env=env)
nro = dist / 'ufc3-bootstrap.nro'
subprocess.run([str(dk / 'tools/bin/elf2nro.exe'), str(elf), str(nro),
                '--nacp=' + str(nacp), '--icon=' + str(dk / 'libnx/default_icon.jpg')], check=True, env=env)
data = elf.read_bytes()
if data[:6] != b'\x7fELF\x02\x01' or struct.unpack_from('<H', data, 18)[0] != 183:
    raise SystemExit('Incorrect ELF architecture')
nm = subprocess.check_output([str(dk / 'devkitA64/bin/aarch64-none-elf-nm.exe'),
                              '--defined-only', str(elf)], text=True)
defined = {line.split()[-1] for line in nm.splitlines() if line.split()}
for name in ['__imp__sub_82B4E130', '__imp__sub_82B4CB68']:
    if name not in defined: raise SystemExit('Actual game function missing: ' + name)
with nro.open('rb') as stream:
    digest = hashlib.file_digest(stream, 'sha256').hexdigest()
data = nro.read_bytes()
if data[16:20] != b'NRO0': raise SystemExit('Missing NRO header')
size = struct.unpack_from('<I', data, 24)[0]
for offset in (32, 40, 48):
    start, extent = struct.unpack_from('<II', data, offset)
    if start % 4096 or start + extent > size: raise SystemExit('Invalid NRO segment')
if data[size:size + 4] != b'ASET': raise SystemExit('Missing NRO assets')
nacp_offset, nacp_size = struct.unpack_from('<QQ', data, size + 24)
if nacp_size != 0x4000 or size + nacp_offset + nacp_size > len(data):
    raise SystemExit('Invalid NACP extent')
title = data[size + nacp_offset:][:512].split(b'\0')[0].decode('utf-8')
if title != 'UFC3 - Runtime Bootstrap': raise SystemExit('Incorrect NACP title')
report = {'artifact': str(nro.relative_to(root)), 'bytes': nro.stat().st_size,
          'sha256': digest, 'architecture': 'AArch64', 'game_functions_linked':
          ['sub_82B4E130', 'sub_82B4CB68'], 'nro_segments_valid': True, 'title': title,
          'hardware_tested': False, 'boots_full_game': False}
(root / 'reports/bootstrap-build.json').write_text(json.dumps(report, indent=2), encoding='utf-8')
print(json.dumps(report, indent=2))
