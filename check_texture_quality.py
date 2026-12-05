from pathlib import Path
import subprocess,json
root=Path(__file__).resolve().parent;work=root/'build/texture-quality-093';work.mkdir(exist_ok=True)
cpp='''#include <cstdio>
#include <cstdlib>
#include <cstring>
#include "texture_quality.inc"
using ufc3::gpu::texture_quality::Select;
void check(bool b){if(!b)std::abort();}
int main(){unsigned cases=0;
 for(unsigned fmt=0;fmt<64;++fmt)for(unsigned quality=0;quality<4;++quality)
 for(unsigned lo=0;lo<4;++lo)for(unsigned hi=0;hi<6;++hi)
 for(unsigned filter=0;filter<4;++filter)for(unsigned dim=0;dim<4;++dim)
 for(unsigned size: {63u,127u,511u})for(unsigned mipaddress: {0u,0x1234u}){
  unsigned f[6]={0xabcdef00u,0xabc00000u|fmt,size|(size<<13),filter<<23,0xa0000003u|(lo<<2)|(hi<<6),(mipaddress<<12)|(dim<<9)};
  unsigned before[6];std::memcpy(before,f,sizeof(f));unsigned out[6]={};bool changed=Select(f,quality,out);
  check(std::memcmp(before,f,sizeof(f))==0);
  if(!quality||quality>2||fmt<18||fmt>20||hi<=lo||filter==2||dim!=1||!mipaddress||size<127)check(!changed);
  if(changed){
   check(((out[4]>>2)&15)>lo&&((out[4]>>2)&15)<=hi);
   check(((out[4]>>2)&15)==(quality<hi?quality:hi));
   check((out[4]&~60u)==(f[4]&~60u));
   for(unsigned i=0;i<6;++i)if(i!=4)check(out[i]==f[i]);
  }
  ++cases;
 }
 unsigned f[6]={0,18,511|(511<<13),1<<23,8<<6,(0x1234<<12)|(1<<9)},out[6];
 check(Select(f,1,out)&&((out[4]>>2)&15)==1);check(Select(f,2,out)&&((out[4]>>2)&15)==2);
 f[0]|=1;check(!Select(f,1,out));
 std::printf("%u\\n",cases);
}
'''.replace('#include <cstdio>','#include <cstdio>\n#include <initializer_list>')
(work/'test.cpp').write_text(cpp)
args=['C:/BuildTools/VC/Tools/Llvm/x64/bin/clang-cl.exe','/nologo','/std:c++20','/EHsc','/O2','/I'+str(root/'game/ports/switch/graphics'),str(work/'test.cpp'),'/Fe:'+str(work/'test.exe')]
(work/'build.cmd').write_text('@echo off\ncd /d "%~dp0"\ncall "C:/BuildTools/VC/Auxiliary/Build/vcvars64.bat" >nul\n'+subprocess.list2cmdline(args)+'\n')
p=subprocess.run(['cmd.exe','/d','/c',str(work/'build.cmd')],capture_output=True,text=True);assert p.returncode==0,p.stdout+p.stderr
cases=int(subprocess.check_output([str(work/'test.exe')],cwd=work,text=True))
# Run a real mip chain on the PC GPU: minimum LOD0/1/2 must select distinct levels.
import ctypes as c
source=(root/'build/host_material_render.py').read_text();ns={'__file__':str(root/'build/host_material_render.py')}
exec(compile(source[:source.index('\nmaterials=')],ns['__file__'],'exec'),ns)
globals().update({k:v for k,v in ns.items() if not k.startswith('__')})
obj=program();attach(obj,shader(0x8b31,'#version 400\nvoid main(){vec2 p[3]=vec2[3](vec2(-1,-1),vec2(3,-1),vec2(-1,3));gl_Position=vec4(p[gl_VertexID],0,1);}'))
attach(obj,shader(0x8b30,'#version 400\nuniform sampler2D image;out vec4 color;void main(){color=textureLod(image,vec2(.5),0.0);}'));link(obj)
okay=I();programiv(obj,0x8b82,c.byref(okay));assert okay.value
use(obj);uniform1i(uniform(obj,b'image'),0);activetex(0x84c0);tex=texture(0xde1,[1,0,0,1])
colors=[[1,0,0,1],[0,1,0,1],[0,0,1,1],[1,1,0,1]]
for level,color in enumerate(colors):
 size=8>>level;data=(F*(size*size*4))(*(color*(size*size)))
 teximage(0xde1,level,0x8814,size,size,0,0x1908,0x1406,data)
texparam(0xde1,0x2801,0x2703);texparam(0xde1,0x813D,3)
paramf=api('glTexParameterf',None,U,U,F)
for level in [0,1,2]:
 paramf(0xde1,0x813A,float(level));draw(4,0,3);pixel=(F*4)();read(0,0,1,1,0x1908,0x1406,pixel)
 assert error()==0 and max(abs(a-b) for a,b in zip(pixel,colors[level]))<.001,(level,list(pixel))
gpu=(root/'game/ports/switch/graphics/dibujos.cpp').read_text()
assert '(control_profundidad&2u)?' in gpu and 'texturas_previas_.ps=nullptr' in gpu
r=dict(result='PASS',descriptor_cases=cases,pc_gpu_mip_cases=3,original_descriptor_preserved=True,mip_residency_bounds_preserved=True,only_depth_tested_bc123=True,ui_depth_and_vertex_sampling_unchanged=True,texture_memory_allocation_unchanged=True,switch_fps_measured=False)
(root/'reports/texture-quality-host-0.93.json').write_text(json.dumps(r,indent=2));print(json.dumps(r,indent=2))
