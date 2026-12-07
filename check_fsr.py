"""Execute the production FSR GLSL on a PC GPU; not a Switch performance test."""
from pathlib import Path
import ctypes as c,json,math,hashlib,subprocess,struct
import argparse
parser=argparse.ArgumentParser();parser.add_argument('--version',default='0.98');fsr_version=parser.parse_args().version
ROOT=Path(__file__).resolve().parent
source=(ROOT/'build/host_material_render.py').read_text()
ns={'__file__':str(ROOT/'build/host_material_render.py')}
exec(compile(source[:source.index('\nmaterials=')],ns['__file__'],'exec'),ns)
globals().update({k:v for k,v in ns.items() if not k.startswith('__')})
programs={}
for stage in ['easu','rcas','bilinear','nearest','native','fxaa','gamma_fxaa','rcas_final','easu_baseline','easu_padded']:
 if stage=='easu_baseline':original=(ROOT/'build/fsr-before-0.134/easu.frag').read_text()
 elif stage in ('easu','rcas','easu_baseline','easu_padded'):original=(ROOT/f'build/fsr-093/{stage}.frag').read_text()
 else:
  renderer=(ROOT/'game/ports/switch/graphics/destinos.cpp').read_text()
  import re
  head=re.search(r'kFsRampa = R"\((.*?)\)";',renderer,re.S).group(1)
  tail=re.search(r'kFsRampaTail=R"\((.*?)\)";',renderer,re.S).group(1)
  helper=(ROOT/'game/ports/switch/graphics/fsr_rcas_source.inc').read_text().split('R"FSR(',1)[1].rsplit(')FSR";',1)[0]
  original='#version 450\n#define RCAS_FINAL '+('1' if stage=='rcas_final' else '0')+'\n#define EXACTA '+('1' if stage in ('native','fxaa','gamma_fxaa') else '0')+'\n#define FXAA '+('1' if stage in ('fxaa','gamma_fxaa') else '0')+'\n#define RAMPA '+('1' if stage=='gamma_fxaa' else '0')+'\n#define GRADUACION 0\n'+head+helper+tail
  original=original.replace('layout(binding = 0)','').replace('layout(binding = 1)','').replace('layout(std140, binding = 0)','layout(std140)')
 text=original.replace('#version 450','#version 400\n#extension GL_ARB_shading_language_packing : require')
 # Expand macros outside the old Intel driver's defective nested preprocessor.
 lines=text.splitlines();directives=[x for x in lines if x.startswith(('#version','#extension'))]
 body='\n'.join(x for x in lines if not x.startswith(('#version','#extension')))
 expanded=subprocess.run(['C:/devkitPro/devkitA64/bin/aarch64-none-elf-cpp.exe','-P','-x','c','-'],input=body,capture_output=True,text=True)
 assert expanded.returncode==0,expanded.stderr
 text='\n'.join(directives)+'\n'+expanded.stdout
 text=text.replace('layout(binding=0) uniform sampler2D','uniform sampler2D').replace('layout(std140,binding=0)','layout(std140)')
 obj=program();attach(obj,shader(0x8b31,'#version 400\nvoid main(){vec2 p[3]=vec2[3](vec2(-1,-1),vec2(3,-1),vec2(-1,3));gl_Position=vec4(p[gl_VertexID],0,1);}'))
 attach(obj,shader(0x8b30,text));link(obj)
 okay=I();programiv(obj,0x8b82,c.byref(okay))
 if not okay.value:
  msg=c.create_string_buffer(65536);programlog(obj,len(msg),None,msg);raise RuntimeError(msg.value.decode())
 blockbind(obj,block(obj,b'Params' if stage in ('easu','rcas','easu_baseline','easu_padded') else b'Rampa'),0);use(obj);uniform1i(uniform(obj,b'tabla'),1);uniform1i(uniform(obj,b'inputImage' if stage in ('easu','rcas','easu_baseline','easu_padded') else b'origen'),0);programs[stage]=obj

def tex(w,h,values):
 activetex(0x84c0);n=texture(0xde1,[0,0,0,1]);a=(F*(w*h*4))(*values)
 teximage(0xde1,0,0x8814,w,h,0,0x1908,0x1406,a);return n

def run(stage,src,w,h,iw,ih,ow,oh):
 if stage=="easu" and (w!=iw or h!=ih):stage="easu_padded"
 output=tex(ow,oh,[0,0,0,0]*(ow*oh));fbtex(0x8d40,0x8ce0,0xde1,output,0)
 assert fbstatus(0x8d40)==0x8cd5
 if stage=='gamma_fxaa':
  gamma_values=[]
  for i in range(256):gamma_values += [math.sqrt(i/255)]*3+[1]
  gamma=tex(256,1,gamma_values);activetex(0x84c1);bindtex(0xde1,gamma)
 activetex(0x84c0);bindtex(0xde1,src);use(programs[stage])
 if stage in ('easu','rcas','easu_baseline','easu_padded'):values=(F*8)(iw,ih,ow,oh,w,h,.5,0)
 else:values=c.create_string_buffer(struct.pack('<8f4i4f',*([0]*7+[1 if stage=='native' else 0]),0,0,ow,oh,iw/ow/w,ih/oh/h,1/w,1/h))
 texparam(0xde1,0x2801,0x2601 if stage=='bilinear' else 0x2600)
 texparam(0xde1,0x2800,0x2601 if stage=='bilinear' else 0x2600)
 ubo=object_id(genbuf)
 bindbuf(0x8a11,ubo);bufdata(0x8a11,c.sizeof(values),values,0x88e8);bindbase(0x8a11,0,ubo)
 viewport(0,0,ow,oh);draw(4,0,3);pixels=(F*(ow*oh*4))();read(0,0,ow,oh,0x1908,0x1406,pixels)
 assert error()==0
 assert all(math.isfinite(x) for x in pixels)
 return output,pixels

cases=[]
for iw,ih,aw,ah,ow,oh in [(24,14,24,14,32,18),(24,14,32,32,32,18),(960,540,1024,1024,1280,720),(32,18,32,32,32,18)]:
 values=[]
 for y in range(ah):
  for x in range(aw):values+=([.2,.4,.6,1] if x<iw and y<ih else [1,0,1,1])
 inp=tex(aw,ah,values)
 if (iw,ih)!=(ow,oh):
  inp,p=run('easu',inp,aw,ah,iw,ih,ow,oh)
  assert max(abs(p[i]-[.2,.4,.6,1][i%4]) for i in range(len(p)))<.002
  aw,ah=ow,oh;iw,ih=ow,oh
 inp,p=run('rcas',inp,aw,ah,iw,ih,ow,oh)
 assert max(abs(p[i]-[.2,.4,.6,1][i%4]) for i in range(len(p)))<.002
 cases.append({'output':[ow,oh],'flat_color_and_padding':'PASS'})
# High contrast and gradients: no NaNs, runaway sharpening, or padding contamination.
for kind in ['edge','gradient','checker','black','white']:
 values=[]
 for y in range(32):
  for x in range(32):
   v=(float(x>11) if kind=='edge' else x/23 if kind=='gradient' else float((x+y)%2) if kind=='checker' else float(kind=='white'))
   values+=([v,v,v,1] if x<24 and y<14 else [1,0,1,1])
 inp=tex(32,32,values);inp,p=run('easu',inp,32,32,24,14,32,18)
 assert min(p)>=-.002 and max(p)<=1.002
 inp,p=run('rcas',inp,32,18,32,18,32,18)
 assert min(p)>=-.002 and max(p)<=1.002
 assert max(abs(p[i]-p[i+1])+abs(p[i]-p[i+2]) for i in range(0,len(p),4))<.002
 cases.append({'pattern':kind,'range_and_channels':'PASS'})
for stage in ['bilinear','nearest']:
 values=[]
 for y in range(32):
  for x in range(32):values+=([x/23,y/13,.25,1] if x<24 and y<14 else [1,0,1,1])
 inp=tex(32,32,values);inp,p=run(stage,inp,32,32,24,14,32,18)
 for y in range(18):
  for x in range(32):
   sx=min(23,max(0,(x+.5)*24/32-.5));sy=min(13,max(0,(y+.5)*14/18-.5))
   if stage=='nearest':sx=math.floor(sx+.5);sy=math.floor(sy+.5)
   expected=[sx/23,sy/13,.25,1]
   assert max(abs(p[(y*32+x)*4+k]-expected[k]) for k in range(4))<.003,(stage,x,y,list(p[(y*32+x)*4:(y*32+x+1)*4]),expected)
 cases.append({'filter':stage,'visible_rectangle_and_padding':'PASS'})
# Native bypass must preserve pixels; no standalone RCAS at1:1.
for kind in ['flat','gradient','asymmetric','checker']:
 values=[]
 for y in range(18):
  for x in range(32):
   v=.4 if kind=='flat' else x/31 if kind=='gradient' else float(x>y) if kind=='asymmetric' else float((x+y)%2)
   values.extend([v,v,v,1])
 inp=tex(32,18,values);_,actual=run('native',inp,32,18,32,18,32,18)
 assert max(abs(a-b) for a,b in zip(values,actual))<.002
 cases.append({'native_output':kind,'unmodified_native_bypass':'PASS'})
# Actual final FXAA variant: flat color remains stable and high contrast stays finite.
for kind in ['flat','diagonal']:
 values=[]
 for y in range(32):
  for x in range(32):
   rgb=[.2,.4,.6] if kind=='flat' else [float(x>y)]*3
   values+=rgb+[1]
 inp=tex(32,32,values);_,pixels=run('fxaa',inp,32,32,32,32,32,32)
 assert all(0<=x<=1 for x in pixels) and max(pixels)>.5
 if kind=='flat':assert max(abs(pixels[i]-[.2,.4,.6,1][i%4]) for i in range(len(pixels)))<.002
 cases.append({'output_fxaa':kind,'finite_and_color_preserved':'PASS'})
contract=(ROOT/'game/ports/switch/graphics/fsr_pass.inc').read_text()
assert '1.f/ancho_salida,1.f/alto_salida,fsr_diagnostic==2?1.f/ancho:1.f/ancho_salida' in contract
assert 'fsr_diagnostic==2?1.f/alto:1.f/alto_salida' in contract
assert '(fxaa?kRampaFxaa:0)' in contract and contract.index('dkCmdBufBindTexture(cmd,DkStage_Fragment,1') < contract.index('pass(fsr_easu_shader_')
# Corrected pipeline: FXAA at render size, then EASU and RCAS, then native copy.
# Non-flat patterns exercise the dependency order; the previous test ran AA after FSR.
for kind in ['flat','diagonal','gradient']:
 values=[]
 for y in range(540):
  for x in range(960):
   rgb=[.2,.4,.6] if kind=='flat' else [float(x>y)]*3 if kind=='diagonal' else [x/959,y/539,.25]
   values.extend(rgb+[1])
 inp=tex(960,540,values);_,pixels=run('fxaa',inp,960,540,960,540,960,540)
 inp=tex(960,540,list(pixels));_,pixels=run('easu',inp,960,540,960,540,1280,720)
 _,reference=run('easu_baseline',inp,960,540,960,540,1280,720)
 assert max(abs(a-b) for a,b in zip(pixels,reference))<.004
 cases.append({'specialized_540p_matches_general_easu':kind,'result':'PASS'})
 inp=tex(1280,720,list(pixels));_,pixels=run('rcas',inp,1280,720,1280,720,1280,720)
 _,fused=run('rcas_final',inp,1280,720,1280,720,1280,720)
 assert max(abs(a-b) for a,b in zip(pixels,fused))<.0001,(kind,max(abs(a-b) for a,b in zip(pixels,fused)))
 inp=tex(1280,720,list(pixels));_,pixels=run('native',inp,1280,720,1280,720,1280,720)
 assert all(math.isfinite(v) and -.003<=v<=1.003 for v in pixels)
 if kind=='flat':assert max(abs(pixels[i]-[.2,.4,.6,1][i%4]) for i in range(len(pixels)))<.003
 if kind=='gradient':
  assert pixels[(360*1280+1100)*4] > pixels[(360*1280+100)*4]+.5
  assert pixels[(600*1280+640)*4+1] > pixels[(100*1280+640)*4+1]+.5
 cases.append({'FXAA_EASU_RCAS_copy_960x540_to_1280x720':kind,'finite_nonblack_and_correct_extent':'PASS'})
# Fused production output must match standalone official RCAS at720p.
for kind in ['flat','diagonal','gradient']:
 values=[]
 for y in range(72):
  for x in range(128):
   values+=([.2,.4,.6] if kind=='flat' else [float(x>y)]*3 if kind=='diagonal' else [x/127,y/71,.25])+[1]
 inp=tex(128,72,values);_,old=run('rcas',inp,128,72,128,72,128,72)
 _,new=run('rcas_final',inp,128,72,128,72,128,72)
 assert max(abs(a-b) for a,b in zip(old,new))<.0001
 cases.append({'fused_rcas_equals_official_separate':kind,'result':'PASS'})
# Differential cases include flat 2x2 interiors with unrelated outer taps.
# The shortcut must preserve AMD's deringing bound, not just a uniform image.
for seed in range(6):
 values=[]
 for y in range(54):
  for x in range(96):
   cell=((x//3)*17+(y//3)*29+seed*43)%256
   rgb=[cell/255,((cell*7+seed)%256)/255,((cell*13+17)%256)/255]
   values+=rgb+[1]
 inp=tex(96,54,values)
 _,reference=run('easu_baseline',inp,96,54,96,54,128,72)
 _,optimized=run('easu',inp,96,54,96,54,128,72)
 difference=max(abs(a-b) for a,b in zip(reference,optimized))
 assert difference<.004,(seed,difference)
 cases.append({'exact_constant_footprint_equivalent':seed,'max_error':difference})
# A nonlinear palette catches accidental double gamma around the FSR passes.
values=[.25,.25,.25,1]*(960*540)
inp=tex(960,540,values);_,pixels=run('gamma_fxaa',inp,960,540,960,540,960,540)
inp=tex(960,540,list(pixels));_,pixels=run('easu',inp,960,540,960,540,1280,720)
inp=tex(1280,720,list(pixels));_,pixels=run('rcas',inp,1280,720,1280,720,1280,720)
inp=tex(1280,720,list(pixels));_,pixels=run('native',inp,1280,720,1280,720,1280,720)
expected=math.sqrt(64/255)
assert max(abs(pixels[i]-(1 if i%4==3 else expected)) for i in range(len(pixels)))<.004
cases.append({'gamma_before_easu_exactly_once':'PASS'})
r=dict(result='PASS',cases=cases,production_algorithm_executed_on_pc_gpu=True,full_540_to_720_case=True,padded_guest_edges_tested=True,upscaled_output_fxaa_preserved=True,aa_before_easu=True,gamma_before_easu_exactly_once=True,native_rcas_removed=True,fused_rcas_matches_separate_at_720p=True,output_contract_sha256=hashlib.sha256((ROOT/'game/ports/switch/graphics/fsr_pass.inc').read_bytes()).hexdigest(),switch_fps_measured=False)
(ROOT/('reports/fsr-host-gpu-'+fsr_version+'.json')).write_text(json.dumps(r,indent=2));print(json.dumps(r,indent=2))
