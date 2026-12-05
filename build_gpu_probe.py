"""Compile and package the standalone Horizon graphics probe."""
import hashlib
import os
import struct
import subprocess
import zipfile
from pathlib import Path

root = Path(__file__).resolve().parent
dk = Path(os.environ.get('DEVKITPRO', 'C:/devkitPro'))
ports = dk / 'portlibs/switch'
nx = dk / 'libnx'
out = root / 'build/gpu-probe'
out.mkdir(exist_ok=True)
elf = out / 'ufc3-gpu.elf'
nacp = out / 'ufc3-gpu.nacp'
nro = out / 'ufc3-gpu.nro'

subprocess.run([
    str(dk / 'devkitA64/bin/aarch64-none-elf-g++.exe'), '-std=gnu++20',
    '-O2', '-Wall', '-Wextra', '-march=armv8-a+crc+crypto', '-mtune=cortex-a57',
    '-fPIE', '-D__SWITCH__', '-DEGL_NO_X11',
    '-I' + str(nx / 'include'), '-I' + str(ports / 'include'),
    '-specs=' + str(nx / 'switch.specs'), str(root / 'runtime/gpu_probe_main.cpp'),
    '-L' + str(nx / 'lib'), '-L' + str(ports / 'lib'),
    '-Wl,--start-group', '-lEGL', '-lGLESv2', '-lglapi', '-ldrm_nouveau', '-lnx', '-lm',
    '-Wl,--end-group', '-o', str(elf),
], cwd=root, check=True)
subprocess.run([str(dk / 'tools/bin/nacptool.exe'), '--create', 'UFC3 - Teste GPU',
                'UFC3 Switch port', '0.1.0', str(nacp)], check=True)
subprocess.run([str(dk / 'tools/bin/elf2nro.exe'), str(elf), str(nro), '--nacp=' + str(nacp),
                '--icon=' + str(nx / 'default_icon.jpg')], check=True)
data = nro.read_bytes()
assert data[0x10:0x14] == b'NRO0'
assert b'Offscreen rasterization and readback PASS' in data
assert b'Textured window readback and eglSwapBuffers PASS' in data
image_size, = struct.unpack_from('<I', data, 24)
assert data[image_size:image_size + 4] == b'ASET'
relative, length = struct.unpack_from('<QQ', data, image_size + 24)
assert length == 0x4000
assert data[image_size + relative:].startswith(b'UFC3 - Teste GPU\0')
output = root / 'ufc3-switch-gpu-probe-0.1.zip'
with zipfile.ZipFile(output, 'w', zipfile.ZIP_DEFLATED, compresslevel=6) as archive:
    archive.write(nro, 'switch/ufc3-gpu/ufc3-gpu.nro')
    archive.write(root / 'runtime/LEIA-ME-GPU.txt', 'LEIA-ME-GPU.txt')
    for name in ('libnx-LICENSE', 'GCC-COPYING.RUNTIME', 'GCC-COPYING3', 'newlib-COPYING'):
        archive.write(root / 'external/runtime-licenses' / name, 'LICENSES/' + name)
with zipfile.ZipFile(output) as archive:
    assert archive.testzip() is None
    assert archive.read('switch/ufc3-gpu/ufc3-gpu.nro') == data
print(f'{output.name} {output.stat().st_size} bytes SHA-256 {hashlib.sha256(output.read_bytes()).hexdigest()}')
