"""Build the pinned deko3d command and memory core for the UFC3 graphics integration."""
import hashlib
import json
import struct
import subprocess
from pathlib import Path

root = Path(__file__).resolve().parent
revision = '678f3ff20ef4229b2653410da7e8328973b2f081'
source_tree = root / 'external/rex-deps' / ('rexglue-sdk-nx-' + revision)
source = source_tree / 'src/ui/deko3d/nucleo.cpp'
header = source_tree / 'include/rex/ui/deko3d/nucleo.h'
compiler = Path('C:/devkitPro/devkitA64/bin/aarch64-none-elf-g++.exe')
output = root / 'build/graphics'
output.mkdir(parents=True, exist_ok=True)
obj = output / 'deko3d_core.o'

upstream = json.loads((root / 'reports/graphics-backend-upstream.json').read_text(encoding='utf-8'))
if upstream['revision'] != revision:
    raise SystemExit('Unexpected graphics SDK revision')
entries = {row['path']: row for row in upstream['tree']['tree']}
for path in (source, header):
    data = path.read_bytes()
    blob = hashlib.sha1(b'blob ' + str(len(data)).encode() + b'\0' + data).hexdigest()
    if blob != entries[path.relative_to(source_tree).as_posix()]['sha']:
        raise SystemExit('Pinned graphics source mismatch: ' + str(path))

flags = ['-std=gnu++23', '-O2', '-D__SWITCH__', '-fPIE', '-ffunction-sections', '-fdata-sections',
         '-march=armv8-a+crc+crypto', '-mtune=cortex-a57', '-mtp=soft',
         '-I' + str(source_tree / 'include'), '-isystem', 'C:/devkitPro/libnx/include']
with (output / 'deko3d-core-compile.log').open('w', encoding='utf-8') as log:
    subprocess.run([str(compiler), *flags, '-c', str(source), '-o', str(obj)],
                   stdout=log, stderr=subprocess.STDOUT, check=True)
data = obj.read_bytes()
if data[:6] != b'\x7fELF\x02\x01' or struct.unpack_from('<H', data, 18)[0] != 183:
    raise SystemExit('Graphics core is not an AArch64 object')
symbols = subprocess.check_output([str(compiler.with_name('aarch64-none-elf-nm.exe')),
                                   '-C', '--defined-only', str(obj)], text=True)
for expected in ('Dispositivo::Crear(bool)', 'Dispositivo::Enviar(', 'Nucleo::Crear('):
    if expected not in symbols:
        raise SystemExit('Graphics core implementation missing: ' + expected)
report = {'result': 'CORE_COMPILE_PASS', 'repository': upstream['repository'], 'revision': revision,
          'source': source.relative_to(root).as_posix(), 'flags': flags,
          'object': obj.relative_to(root).as_posix(), 'object_sha256': hashlib.sha256(data).hexdigest(),
          'architecture': 'AArch64', 'pinned_source_blobs_verified': True,
          'linked_to_ufc3_runtime': False, 'game_frame_rendered': False,
          'remaining': ['adapt the PM4 ring reader to the current graphics interface',
                        'translate the extracted UFC3 shaders',
                        'link the renderer and presentation layer',
                        'validate a game frame on the Switch']}
(root / 'reports/graphics-backend-build.json').write_text(json.dumps(report, indent=2), encoding='utf-8')
print('Pinned deko3d command and memory core compiled for AArch64')
