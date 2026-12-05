"""Production rectangle checks and an offscreen GPU replay of the six-face clear sequence."""
from pathlib import Path
import subprocess,json,hashlib,ctypes as c,sys
ROOT=Path(__file__).resolve().parent;work=ROOT/'build/resolve-clear-0.78';work.mkdir(exist_ok=True)
gpu=ROOT/'game/ports/switch/graphics'
cpp=work/'rect.cpp';exe=work/'rect.exe'
cpp.write_text('''#include "resolve_clear.inc"
#include <cstdio>
#include <cstdlib>
#include <initializer_list>
int main(){unsigned count=0;
 for(unsigned scale:{1u,2u})for(int x0=-8;x0<70;x0+=7)for(int y0=-8;y0<70;y0+=9)
 for(int w:{-1,0,1,8,64,400})for(int h:{-1,0,1,8,64,720}){
  auto r=ufc3::gpu::clear::Region(x0,y0,x0+w,y0+h,scale,64,64);
  unsigned pixels=0;
  for(unsigned y=0;y<64;++y)for(unsigned x=0;x<64;++x){
   bool expected=int(x)>=x0*int(scale)&&int(x)<(x0+w)*int(scale)&&int(y)>=y0*int(scale)&&int(y)<(y0+h)*int(scale);
   bool actual=x>=r.x&&x<r.x+r.width&&y>=r.y&&y<r.y+r.height;
   if(actual!=expected)std::abort();pixels+=actual;
  }
  if(r.Empty()!=(pixels==0)||r.Covers(64,64)!=(pixels==4096))std::abort();++count;
 }
 std::printf("cases %u\\n",count);
 for(unsigned scale:{1u,2u})for(int face=0;face<6;++face){
  auto r=ufc3::gpu::clear::Region(face*64,0,(face+1)*64,64,scale,400*scale,720*scale);
  std::printf("%u %u %u %u %u\\n",scale,r.x,r.y,r.width,r.height);
 }
}''')
args=['C:/BuildTools/VC/Tools/Llvm/x64/bin/clang-cl.exe','/nologo','/std:c++20','/O2','/EHsc','/I'+str(gpu),str(cpp),'/Fe:'+str(exe)]
batch=work/'build.cmd';batch.write_text('@echo off\ncd /d "%~dp0"\ncall "C:/BuildTools/VC/Auxiliary/Build/vcvars64.bat" >nul\n'+subprocess.list2cmdline(args)+'\n')
p=subprocess.run(['cmd.exe','/d','/c',str(batch)],capture_output=True,text=True);assert p.returncode==0,p.stdout+p.stderr
lines=subprocess.check_output([str(exe)],text=True).splitlines();cases=int(lines[0].split()[1]);rects=[list(map(int,line.split())) for line in lines[1:]]
namespace={'__file__':str(ROOT/'build/host_material_render.py')}
source=(ROOT/'build/host_material_render.py').read_text();exec(compile(source[:source.index('\nresults=[]')],namespace['__file__'],'exec'),namespace)
api=namespace['api'];I=namespace['I'];U=namespace['U'];F=namespace['F'];P=namespace['P']
enable=api('glEnable',None,U);disable=api('glDisable',None,U);scissor=api('glScissor',None,I,I,I,I)
clear=namespace['clear'];clearcolor=namespace['clearcolor'];read=namespace['read'];teximage=namespace['teximage'];bindtex=namespace['bindtex']
clear_depth=api('glClearDepth',None,c.c_double)
results=[]
colors=[(1.,0.,0.,1.),(0.,1.,0.,1.),(0.,0.,1.,1.),(1.,1.,0.,1.),(1.,0.,1.,1.),(0.,1.,1.,1.)]
for scale in [1,2]:
 width,height=400*scale,720*scale
 namespace['activetex'](0x84c0);bindtex(0xde1,namespace['output']);teximage(0xde1,0,0x8814,width,height,0,0x1908,0x1406,None)
 depth=namespace['object_id'](namespace['gentex']);bindtex(0xde1,depth);teximage(0xde1,0,0x8cac,width,height,0,0x1902,0x1406,None)
 namespace['fbtex'](0x8d40,0x8d00,0xde1,depth,0);assert namespace['fbstatus'](0x8d40)==0x8cd5
 def pixel(x,y,kind=0x1908):
  value=(F*(4 if kind==0x1908 else 1))();read(x,y,1,1,kind,0x1406,value);return list(value)
 for old in [True,False]:
  disable(0x0c11);clearcolor(.125,.25,.5,.75);clear_depth(.75);clear(0x4000|0x100)
  enable(0x0c11)
  for face,color in enumerate(colors):
   scissor(face*64*scale,0,64*scale,64*scale);clearcolor(*color);clear_depth((face+1)/8);clear(0x4000|0x100)
  captured=[];depths=[]
  for face,rect in enumerate([r for r in rects if r[0]==scale]):
   captured.append(pixel((face*64+32)*scale,32*scale));depths.append(pixel((face*64+32)*scale,32*scale,0x1902)[0])
   scissor(0,0,width,height) if old else scissor(*rect[1:])
   clearcolor(0,0,0,1);clear_depth(1);clear(0x4000|0x100)
  expected=[colors[0]]+[(0,0,0,1)]*5 if old else colors
  assert all(abs(a-b)<1e-6 for actual,want in zip(captured,expected) for a,b in zip(actual,want)),captured
  expected_z=[.125]+[1]*5 if old else [(i+1)/8 for i in range(6)]
  assert all(abs(a-b)<1e-6 for a,b in zip(depths,expected_z)),depths
  padding=pixel(390*scale,100*scale)
  assert padding==([0,0,0,1] if old else [.125,.25,.5,.75]),padding
  assert namespace['error']()==0
  results.append(dict(sample_space_scale=scale,old_whole_image_clear=old,faces=captured,depth=depths,padding=padding))
report=dict(result='PASS',version='0.78.0',production_rectangle_cases=cases,
 production_rectangles_used_on_gpu=True,old_first_face_only_failure_reproduced=True,
 fixed_all_six_faces_preserved=True,color_and_depth_tested=True,scales=[1,2],padding_preserved=True,
 helper_sha256=hashlib.sha256((gpu/'resolve_clear.inc').read_bytes()).hexdigest(),
 actual_switch_fight_verified=False,results=results)
(ROOT/'reports/resolve-clear-host-gpu-0.78.json').write_text(json.dumps(report,indent=2))
print(json.dumps({k:v for k,v in report.items() if k!='results'},indent=2))
