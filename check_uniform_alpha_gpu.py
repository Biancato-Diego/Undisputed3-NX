"""Compare actual hot skin shaders with and without a passing uniform kill."""
from pathlib import Path
import json,hashlib,math,ctypes as c,re,struct
ROOT=Path(__file__).resolve().parent
source=(ROOT/'build/host_material_render.py').read_text()
# A flat(.5,.5,.5) normal-map fixture can produce a zero reconstructed
# direction. Use a nonzero normal for these synthetic texture samples.
source=source.replace('[0.5,0.5,0.5,0.5] if slot in (1,4,6)','[0.4,0.6,0.8,0.9] if slot in (1,4,6)')
ns={'__file__':str(ROOT/'build/host_material_render.py')}
exec(compile(source[:source.index('\nresults=')],ns['__file__'],'exec'),ns)
globals().update({k:v for k,v in ns.items() if not k.startswith('__')})
report=json.loads((ROOT/'reports/uniform-alpha-compiler-0.136.json').read_text())
checks=[]
capture=ROOT/'reports/hardware-0.133/draws_c1.txt'
capture_lines=capture.read_text().splitlines()
fixtures=[]
for row in report['materials']:
 if row['index']not in [105,334,382]:continue
 snapshot=next(x for x in capture_lines if x.startswith(f'  m PS n{row["index"]} '))
 constants=re.search(r' constants=([0-9A-F,]+)',snapshot)[1].strip(',').split(',')
 assert len(constants)==1024
 c.memmove(ps,struct.pack('<1024I',*(int(v,16)for v in constants)),4096)
 fixtures.append(dict(shader=row['index'],capture=str(capture.relative_to(ROOT)),constants_sha256=hashlib.sha256(struct.pack('<1024I',*(int(v,16)for v in constants))).hexdigest()))
 old=ROOT/'build/uniform-alpha-0136'/f'ps{row["index"]}.glsl';new=ROOT/row['source']
 for alpha,threshold in [(1,0),(1,.5),(.5,0),(0,-.5)]:
  ps[row['alpha_word']]=alpha
  bindbuf(0x8a11,psbuffer);bufdata(0x8a11,c.sizeof(ps),ps,0x88e8)
  for factor in [.125,1,8]:
   expected=execute(old,factor,threshold);actual=execute(new,factor,threshold)
   assert all(abs(a-b)<=max(1e-5,abs(a)*1e-5) for a,b in zip(expected,actual)),(row['index'],alpha,threshold,factor,expected,actual)
   checks.append(dict(shader=row['index'],alpha=alpha,reference=threshold,output_exponent=factor,max_error=max(abs(a-b)for a,b in zip(expected,actual))))
 # Failed alpha remains a real discard in the original fallback shader.
 ps[row['alpha_word']]=.5;bindbuf(0x8a11,psbuffer);bufdata(0x8a11,c.sizeof(ps),ps,0x88e8)
 rejected=execute(old,1,1)
 assert rejected==[.125,.25,.5,.75],(row['index'],rejected)
checks_count=len(checks)
assert checks_count==36
result=dict(result='PASS',cases=checks,fixtures=fixtures,actual_hot_skin_programs=3,shader527_excluded=True,original_failing_discard_preserved=True,executed_on_pc_gpu=True,switch_performance_measured=False,sources={str(Path(row['source'])):row['source_sha256'] for row in report['materials'] if row['index']in [105,334,382]})
(ROOT/'reports/uniform-alpha-gpu-0.150.json').write_text(json.dumps(result,indent=2));print(json.dumps(dict(result='PASS',pixel_comparisons=checks_count,hot_shaders=3,switch_performance_measured=False)))
