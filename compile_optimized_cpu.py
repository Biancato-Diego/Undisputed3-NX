"""Compile only the exact generated PPC units with safe optimized semantics."""
from pathlib import Path
import concurrent.futures,hashlib,json,subprocess,time,os
root=Path(__file__).resolve().parent
dk=Path('C:/devkitPro');sdk=root/'external/rexglue-win/win-amd64'
out=root/'build/cpu-O2';out.mkdir(exist_ok=True)
generated=root/'game/generated/default'
cc=dk/'devkitA64/bin/aarch64-none-elf-g++.exe'
flags=[str(cc),'-std=gnu++23','-O2','-fno-strict-aliasing','-fwrapv','-ffp-contract=off',
 '-march=armv8-a+crc+crypto','-mtune=cortex-a57','-mtp=soft','-fPIE','-ffunction-sections','-fdata-sections',
 '-D__SWITCH__','-DNDEBUG','-DSPDLOG_FMT_EXTERNAL','-DFMT_HEADER_ONLY','-DSPDLOG_COMPILED_LIB','-Wall','-Werror=attributes',
 '-include',str(root/'game/ports/switch/recomp_support.h'),'-I'+str(root/'sdk-overlay'),'-isystem',str(sdk/'include'),
 '-I'+str(root/'game/ports/switch'),'-I'+str(root/'sdk-overlay-src'),
 '-I'+str(root/'external/rexglue-source/rexglue-sdk-0.10.0/thirdparty'),'-isystem',str(sdk/'include/utf8cpp'),
 '-isystem',str(dk/'libnx/include'),'-I'+str(generated),'-isystem',str(dk/'portlibs/switch/include')]
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
digest=hashlib.sha256(json.dumps(flags).encode())
for directory in [sdk/'include/rex',root/'sdk-overlay',root/'game/ports/switch']:
 for p in sorted(directory.rglob('*.h')):
  if 'graphics' in p.parts:continue
  digest.update(str(p).encode());digest.update(p.read_bytes())
for p in sorted(generated.glob('*.h')):digest.update(p.name.encode());digest.update(p.read_bytes())
common_sha=digest.hexdigest()
pch=out/'ufc3_optimized_pch.h';pch.write_text('#include "'+(generated/'ufc3_pch.h').as_posix()+'"\n',encoding='utf-8')
stamp=out/'optimized-pch.signature'
if not pch.with_suffix('.h.gch').exists() or not stamp.exists() or stamp.read_text()!=common_sha:
 with (out/'optimized-pch.log').open('w') as log:
  result=subprocess.run(flags+['-x','c++-header',str(pch),'-o',str(pch)+'.gch'],stdout=log,stderr=subprocess.STDOUT)
 if result.returncode:raise SystemExit('PCH failed: '+str(out/'optimized-pch.log'))
 stamp.write_text(common_sha)
print('PCH ready; compiling 283 original generated units at O2 with wrap/alias/FP safeguards; jobs=3',flush=True)
sources=sorted(generated.glob('*.cpp'));assert len(sources)==283
progress=out/'optimized-progress.json';completed=[]
def compile_one(src):
 obj=out/(src.stem+'.o');stamp=out/(src.stem+'.optimized-signature');log=out/(src.stem+'.optimized.log')
 sig=hashlib.sha256((common_sha+str(src)).encode()+src.read_bytes()).hexdigest();start=time.monotonic()
 if obj.exists() and stamp.exists() and stamp.read_text()==sig:
  return {'source':src.relative_to(root).as_posix(),'returncode':0,'cached':True,'seconds':0,'object_bytes':obj.stat().st_size,'source_sha256':sha(src)}
 stamp.unlink(missing_ok=True)
 with log.open('w') as f:result=subprocess.run(flags+['-include',str(pch),'-c',str(src),'-o',str(obj)],stdout=f,stderr=subprocess.STDOUT)
 if result.returncode==0:stamp.write_text(sig)
 return {'source':src.relative_to(root).as_posix(),'returncode':result.returncode,'cached':False,'seconds':round(time.monotonic()-start,2),'object_bytes':obj.stat().st_size if result.returncode==0 else 0,'source_sha256':sha(src),'log':log.relative_to(root).as_posix()}
with concurrent.futures.ThreadPoolExecutor(max_workers=3) as pool:
 for row in pool.map(compile_one,sources):
  completed.append(row);progress.write_text(json.dumps({'completed':len(completed),'total':len(sources),'failed':sum(r['returncode']!=0 for r in completed),'last':row},indent=2),encoding='utf-8')
  print(json.dumps({'completed':len(completed),'total':len(sources),'source':row['source'],'seconds':row['seconds'],'returncode':row['returncode']}),flush=True)
report=root/'reports/cpu-full-O2.json';report.write_text(json.dumps(completed,indent=2),encoding='utf-8')
if any(r['returncode'] for r in completed):raise SystemExit('Optimized CPU compilation failed; archive not emitted')
archive=out/'libufc3-ppc.a';ar=dk/'devkitA64/bin/aarch64-none-elf-ar.exe'
mri='CREATE '+archive.as_posix()+'\n'+''.join('ADDMOD '+(out/(p.stem+'.o')).as_posix()+'\n' for p in sources)+'SAVE\nEND\n'
subprocess.run([str(ar),'-M'],input=mri,text=True,check=True)
provenance={'optimization':'O2','generated_units':len(sources),'jobs':3,'flags':flags,'header_inputs_sha256':common_sha,'archive':archive.relative_to(root).as_posix(),'archive_sha256':sha(archive),'original_source_bodies_changed':False,'wrap_signed_arithmetic':True,'strict_aliasing_disabled':True,'unintended_fp_contraction_disabled':True}
(root/'reports/optimized-cpu-build.json').write_text(json.dumps(provenance,indent=2),encoding='utf-8')
print('PASS: optimized original CPU archive complete',flush=True)
