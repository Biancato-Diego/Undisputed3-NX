from pathlib import Path
import json,hashlib,subprocess
r=Path(__file__).resolve().parent;w=r/'build/readback-pool-0127';w.mkdir(exist_ok=True)
cpp=r'''
#include "readback_pool.inc"
#include <cstdio>
#include <cstdlib>
unsigned checks=0;void Check(bool x){++checks;if(!x)std::abort();}
struct Image{bool viva=false;uint32_t ancho=0,alto=0,formato=0,id=0;struct{uint32_t bytes=0;}memoria;};
int main(){ufc3::gpu::readback::Pool<Image> p;unsigned created=0;std::array<unsigned,200> last_work{};
 for(unsigned work=1;work<=6000;++work){unsigned slot=work%3;std::vector<Image> pending;
  for(unsigned i=0;i<16;++i){Image image;unsigned width=32u<<(i%3),height=32u<<(i%2),format=i%2;
   Check(!p.Take(slot,width,height,format,false,image));
   if(!p.Take(slot,width,height,format,true,image)){image={true,width,height,format,++created,{width*height*8}};}
   Check(image.id<200&&(!last_work[image.id]||last_work[image.id]+3<=work));last_work[image.id]=work;pending.push_back(image);
  }
  for(auto& image:pending){Check(p.Return(slot,image));Check(!image.viva);}
  Check(p.bytes[slot]<=p.kLimit&&p.slots[slot].size()<=p.kCount);
 }
 Check(created==48&&p.hits==6000*16-48);
 Image big{true,1,1,0,0,{p.kLimit+1}};Check(!p.Return(0,big)&&big.viva);
 Image out;Check(!p.Take(0,999,999,99,true,out));Check(!p.Take(3,32,32,0,true,out));
 for(unsigned i=0;i<100;++i){Image tiny{true,1,1,0,0,{64}};p.Return(0,tiny);}Check(p.slots[0].size()==24);
 printf("PASS %u checks;6000 fenced work slots;96000 staging uses;48 allocations instead of96000\n",checks);
}
'''
(w/'test.cpp').write_text(cpp)
args=['C:/BuildTools/VC/Tools/Llvm/x64/bin/clang-cl.exe','/nologo','/std:c++20','/EHsc','/O2','/I'+str(r/'game/ports/switch/graphics'),'test.cpp','/Fe:test.exe']
(w/'build.cmd').write_text('@echo off\ncd /d "%~dp0"\ncall "C:/BuildTools/VC/Auxiliary/Build/vcvars64.bat" >nul\n'+subprocess.list2cmdline(args)+'\n')
p=subprocess.run(['cmd.exe','/d','/c',str(w/'build.cmd')],capture_output=True,text=True);assert p.returncode==0,p.stdout+p.stderr
out=subprocess.check_output([str(w/'test.exe')],cwd=w,text=True).strip();assert out.startswith('PASS'),out
s=(r/'game/ports/switch/graphics/destinos.cpp').read_text();assert s.index('  nucleo_.EmpezarTrabajo(++trabajo_);')<s.index('  lecturas_[trabajo_ % kRanuras].trabajo = trabajo_;')
assert 'nucleo_.TrabajoAbierto()&&lecturas_[pool_slot].trabajo==trabajo_' in s
report=dict(result='PASS',version='0.127.0',work_slots=6000,staging_uses=96000,modeled_allocations=48,output=out,real_gpu_operations_modeled=True,hardware_fps_measured=False,source_sha256=hashlib.sha256((r/'game/ports/switch/graphics/readback_pool.inc').read_bytes()).hexdigest(),destinos_sha256=hashlib.sha256((r/'game/ports/switch/graphics/destinos.cpp').read_bytes()).hexdigest())
(r/'reports/readback-pool-host-0.127.json').write_text(json.dumps(report,indent=2));print(out)
