"""Package the unchanged verified 0.14 with a small, separately logged launcher."""
import hashlib
import json
import os
import shutil
import struct
import subprocess
import zipfile
from pathlib import Path

root = Path(__file__).resolve().parent
dk = Path('C:/devkitPro')
env = os.environ.copy(); env['DEVKITPRO'] = dk.as_posix()
out = root / 'build/launch-014'; out.mkdir(parents=True, exist_ok=True)
dist = root / 'launch-014-dist'
app = dist / 'switch/ufc3-iniciar-014'; app.mkdir(parents=True, exist_ok=True)
runtime = dist / 'switch/ufc3/ufc3-runtime.nro'; runtime.parent.mkdir(parents=True, exist_ok=True)
base = json.loads((root / 'reports/runtime-build-0.14.json').read_text(encoding='utf-8'))
package = json.loads((root / 'reports/runtime-package-0.14.json').read_text(encoding='utf-8'))
original = root / package['package']
with original.open('rb') as stream:
    if hashlib.file_digest(stream, 'sha256').hexdigest() != package['sha256']:
        raise SystemExit('Original 0.14 package differs from frozen verification')
with zipfile.ZipFile(original) as z:
    runtime.write_bytes(z.read('switch/ufc3/ufc3-runtime.nro'))
    licenses = [name for name in z.namelist() if name.startswith('LICENSES/')]
    for name in licenses:
        path = dist / name; path.parent.mkdir(parents=True, exist_ok=True); path.write_bytes(z.read(name))
if hashlib.sha256(runtime.read_bytes()).hexdigest() != base['sha256']:
    raise SystemExit('Runtime must remain byte-identical to the verified 0.14')
(out / 'runtime_identity.h').write_text('#pragma once\n#include <cstdint>\n'
    + f'constexpr uint64_t kRuntimeBytes = {base["bytes"]}ull;\n'
    + 'constexpr unsigned char kRuntimeSha[32] = {' + ','.join('0x'+base['sha256'][i:i+2] for i in range(0,64,2)) + '};\n', encoding='utf-8')
cc = str(dk / 'devkitA64/bin/aarch64-none-elf-g++.exe')
elf = out / 'ufc3-launch-014.elf'
cmd = [cc, '-std=gnu++23', '-O2', '-march=armv8-a+crc+crypto', '-mtune=cortex-a57',
       '-mtp=soft', '-fPIE', '-D__SWITCH__', '-ffunction-sections', '-fdata-sections', '-Wall', '-Wextra', '-Werror',
       '-isystem', str(dk/'libnx/include'), '-I'+str(out), '-specs='+str(dk/'libnx/switch.specs'),
       str(root/'runtime/launch_014.cpp'), '-L'+str(dk/'libnx/lib'), '-lnx', '-o', str(elf)]
with (out/'compile.log').open('w', encoding='utf-8') as stream:
    run = subprocess.run(cmd, stdout=stream, stderr=subprocess.STDOUT, env=env)
if run.returncode: raise SystemExit((out/'compile.log').read_text(encoding='utf-8', errors='replace'))
nacp = out / 'launch.nacp'
title = 'UFC3 0.14 - Iniciar'
subprocess.run([str(dk/'tools/bin/nacptool.exe'), '--create', title, 'UFC3 Switch port', '0.14.0', str(nacp)], check=True, env=env)
nro = app / 'ufc3-iniciar-014.nro'
subprocess.run([str(dk/'tools/bin/elf2nro.exe'), str(elf), str(nro), '--nacp='+str(nacp), '--icon='+str(dk/'libnx/default_icon.jpg')], check=True, env=env)
data = nro.read_bytes()
if data[16:20] != b'NRO0': raise SystemExit('Invalid launcher NRO')
image = struct.unpack_from('<I', data, 24)[0]
previous_end = 0
for at in (32,40,48):
    begin, size = struct.unpack_from('<II', data, at)
    if begin % 4096 or begin < previous_end or begin+size > image: raise SystemExit('Invalid launcher segment')
    previous_end = begin+size
asset, extent = struct.unpack_from('<QQ', data, image+24)
if data[image:image+4] != b'ASET' or extent != 0x4000 or image+asset+extent > len(data): raise SystemExit('Invalid launcher NACP')
if data[image+asset:image+asset+512].split(b'\0')[0].decode() != title: raise SystemExit('Incorrect visible launcher title')
readme = root/'runtime/LEIA-ME-0.14-iniciar.txt'
shutil.copyfile(readme, dist/'LEIA-ME.txt')
info = {'launcher_title':title,'launcher_version':'0.14-L1','launcher_bytes':len(data),
        'launcher_sha256':hashlib.sha256(data).hexdigest(),'launcher_format_validation':'PASS',
        'launcher_source_sha256':hashlib.sha256((root/'runtime/launch_014.cpp').read_bytes()).hexdigest(),
        'runtime_byte_identical_to_verified_0_14':True,'runtime_sha256':base['sha256'],
        'runtime_build':base,'boot_log':'/switch/ufc3/boot-0.14.log',
        'runtime_log':'/switch/ufc3/runtime.log','hardware_tested':False,
        'purpose':'Verify installed NRO and launch the same 0.14; cause of reported early exit remains unconfirmed'}
(dist/'BUILD-INFO.json').write_text(json.dumps(info,indent=2),encoding='utf-8')
paths = [runtime,nro,dist/'LEIA-ME.txt',dist/'BUILD-INFO.json']+[dist/name for name in licenses]
output = root/'ufc3-switch-runtime-0.14-iniciar.zip'
with zipfile.ZipFile(output,'w',zipfile.ZIP_DEFLATED,compresslevel=9) as z:
    for p in paths:z.write(p,p.relative_to(dist).as_posix())
with zipfile.ZipFile(output) as z:
    if z.testzip() is not None:raise SystemExit('ZIP integrity failure')
    if set(z.namelist()) != {p.relative_to(dist).as_posix() for p in paths}:raise SystemExit('Unexpected package content')
    if hashlib.sha256(z.read('switch/ufc3/ufc3-runtime.nro')).hexdigest() != base['sha256']:raise SystemExit('Runtime changed in package')
report = {'package':output.name,'bytes':output.stat().st_size,'sha256':hashlib.sha256(output.read_bytes()).hexdigest(),
          'launcher':info,'zip_integrity':'PASS','file_count':len(paths),'includes_raw_game_assets':False}
(root/'reports/launcher-package-0.14.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
print(json.dumps({k:v for k,v in report.items() if k!='launcher'},indent=2))
