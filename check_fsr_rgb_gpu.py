"""Compare direct RGB EASU against the previous native gather shader on PC GPU."""
from pathlib import Path
import argparse,json,hashlib,random
p=argparse.ArgumentParser();p.add_argument('--version',default='0.144');version=p.parse_args().version
ROOT=Path(__file__).resolve().parent
w=ROOT/'build/fsr-rgb-fetch-0144'
setup=(ROOT/'check_fsr.py').read_text().split('\ncases=[]',1)[0]
# Reuse the existing actual GL shader harness, not a CPU reimplementation.
setup=setup.replace("parser.parse_args().version","parser.parse_args([]).version")
# Keep differential output FLOAT even though the full-pipeline harness now
# matches RGBA8 targets. Only the source upload below is quantized.
setup=setup.replace('teximage(0xde1,0,0x8058,w,h','teximage(0xde1,0,0x8814,w,h')
setup=setup.replace("(ROOT/'build/fsr-before-0.134/easu.frag').read_text()","(ROOT/'build/fsr-rgb-fetch-0144/easu-before.frag').read_text()")
setup=setup.replace("elif stage in ('easu','rcas','easu_baseline','easu_padded'):original=", "elif stage=='easu':original=(ROOT/'build/fsr-rgb-fetch-0144/easu-rgb.frag').read_text()\n elif stage in ('rcas','easu_baseline','easu_padded'):original=")
namespace={'__file__':str(ROOT/'check_fsr.py')};exec(compile(setup,str(ROOT/'check_fsr.py'),'exec'),namespace)
tex,run=namespace['tex'],namespace['run']
cases=[]
for iw,ih,ow,oh in [(8,6,13,11),(24,14,32,18),(96,54,128,72),(960,540,1280,720)]:
 for kind in ['random','cells','edge','gradient','black','flat']:
  rng=random.Random(144);values=[]
  for y in range(ih):
   for x in range(iw):
    if kind=='random':rgb=[rng.randrange(256)/255 for _ in range(3)]
    elif kind=='cells':
     cell=((x//3)*17+(y//3)*29)%256;rgb=[cell/255,((cell*7)%256)/255,((cell*13+17)%256)/255]
    elif kind=='edge':rgb=[float(x>y),float(x>iw//2),float(y>ih//2)]
    elif kind=='gradient':rgb=[x/(iw-1),y/(ih-1),.25]
    elif kind=='black':rgb=[0,0,0]
    else:rgb=[51/255,102/255,153/255]
    values+=rgb+[1]
  image=tex(iw,ih,values)
  # The real renderer always creates an RGBA8 UNORM prepass image. Keep
  # FLOAT output readback to compare calculations before final quantization.
  F=namespace['F'];upload=(F*len(values))(*values)
  namespace['teximage'](0xde1,0,0x8058,iw,ih,0,0x1908,0x1406,upload)
  _,old=run('easu_baseline',image,iw,ih,iw,ih,ow,oh)
  _,new=run('easu',image,iw,ih,iw,ih,ow,oh)
  error=max(abs(a-b) for a,b in zip(old,new));
  if error>=1e-5:
   worst=max(range(len(old)),key=lambda i:abs(old[i]-new[i]));print('worst',worst//4%ow,worst//4//ow,list(old[worst//4*4:worst//4*4+4]),list(new[worst//4*4:worst//4*4+4]),flush=True)
  assert error<1e-5,(iw,ih,kind,error)
  cases.append(dict(input=[iw,ih],output=[ow,oh],pattern=kind,max_error=error,pixels=ow*oh))
report=dict(result='PASS',version=version+'.0',cases=cases,maximum_error=max(x['max_error'] for x in cases),comparison='actual previous gather EASU versus direct-RGB EASU',same_fp32_kernel=True,all_twelve_taps_retained=True,integer_edge_clamp=True,constant_footprint_shortcut_retained=True,pc_gpu_execution=True,switch_gain_verified=False,files={name:hashlib.sha256((ROOT/name).read_bytes()).hexdigest() for name in ['fsr_rgb_fetch.py','build/fsr-rgb-fetch-0144/easu-before.frag','build/fsr-rgb-fetch-0144/easu-rgb.frag','build/fsr-rgb-fetch-0144/easu-rgb.dksh']})
report.update(input_internal_format='RGBA8 UNORM, matching production prepass',comparison_output_internal_format='RGBA32F',float_input_equivalence_claimed=False)
(ROOT/f'reports/fsr-rgb-gpu-{version}.json').write_text(json.dumps(report,indent=2));print(json.dumps(report,indent=2))
