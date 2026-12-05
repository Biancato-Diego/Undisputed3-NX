"""Compile the pinned renderer against current UFC3 runtime headers, without linking it."""
import hashlib
import json
from pathlib import Path
import struct
import subprocess

ROOT = Path(__file__).resolve().parent
REVISION = '678f3ff20ef4229b2653410da7e8328973b2f081'
sdk = ROOT / 'external/rex-deps' / ('rexglue-sdk-nx-' + REVISION)
compiler = Path('C:/devkitPro/devkitA64/bin/aarch64-none-elf-g++.exe')
output = ROOT / 'build/graphics/current-runtime'
output.mkdir(parents=True, exist_ok=True)
tree = json.loads((ROOT / 'reports/graphics-backend-upstream.json').read_text())
assert tree['revision'] == REVISION
entries = {row['path']: row for row in tree['tree']['tree']}
paths = ['src/x360/deko/' + name + '.cpp' for name in ('geometria', 'destinos', 'dibujos', 'texturas')]
for relative in paths:
    data = (sdk / relative).read_bytes()
    assert hashlib.sha1(b'blob ' + str(len(data)).encode() + b'\0' + data).hexdigest() == entries[relative]['sha']
# Current headers come first: compiling exclusively against the new SDK could
# conceal incompatible inline access to the old Memory/Runtime object layout.
flags = ['-std=gnu++23', '-O2', '-D__SWITCH__', '-fPIE', '-ffunction-sections', '-fdata-sections',
         '-DSPDLOG_FMT_EXTERNAL', '-DSPDLOG_COMPILED_LIB', '-DFMT_HEADER_ONLY',
         '-march=armv8-a+crc+crypto', '-mtune=cortex-a57', '-mtp=soft',
         '-I' + str(ROOT / 'include'), '-I' + str(ROOT / 'sdk-overlay'),
         '-I' + str(ROOT / 'external/rexglue-win/win-amd64/include'),
         '-I' + str(sdk / 'include'), '-isystem', 'C:/devkitPro/libnx/include']
results = []
for relative in paths:
    source = sdk / relative
    obj = output / (source.stem + '.o')
    log = output / (source.stem + '.log')
    with log.open('w', encoding='utf-8') as stream:
        code = subprocess.run([str(compiler), *flags, '-c', str(source), '-o', str(obj)],
                              stdout=stream, stderr=subprocess.STDOUT).returncode
    row = {'source': relative, 'returncode': code, 'log': log.relative_to(ROOT).as_posix()}
    if not code:
        data = obj.read_bytes()
        assert data[:6] == b'\x7fELF\x02\x01' and struct.unpack_from('<H', data, 18)[0] == 183
        row.update(object=obj.relative_to(ROOT).as_posix(), sha256=hashlib.sha256(data).hexdigest(), bytes=len(data))
    results.append(row)
    print(json.dumps(row), flush=True)
report = {'result': 'COMPILE_PASS' if all(not row['returncode'] for row in results) else 'NEEDS_ADAPTATION',
          'sdk_revision': REVISION, 'current_runtime_headers_precede_new_sdk': True,
          'architecture': 'AArch64', 'units': results,
          'linked_to_runtime': False, 'hardware_frame_rendered': False}
(ROOT / 'reports/graphics-current-runtime-compatibility.json').write_text(json.dumps(report, indent=2))
print(report['result'])
