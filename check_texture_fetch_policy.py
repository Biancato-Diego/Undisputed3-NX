"""Compile the real preparation guards and compare with the PC port's policy."""
from pathlib import Path
import subprocess,json,hashlib,zipfile
root=Path(__file__).resolve().parent;gpu=root/'game/ports/switch/graphics';work=root/'build/texture-fetch-policy';work.mkdir(exist_ok=True)
t=(gpu/'texturas.cpp').read_text();start=t.index('  ancho_out = 0;');end=t.index('  // Signs,',start);guards=t[start:end]
old=guards.replace('!ufc3::gpu::texture::ReadableFetch(f[0])','(f[0] & 0x3) != uint32_t(xenos::FetchConstantType::kTexture)')
with zipfile.ZipFile(root.parent/'UFC3MONS-main.zip') as z:pc=z.read('UFC3MONS-main/app/common/main.cpp')
assert b'SetFlagByName("gpu_allow_invalid_fetch_constants", "true")' in pc
(work/'pc-main.cpp').write_bytes(pc)
cpp='''#include "texture_fetch_policy.inc"
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <initializer_list>
namespace xenos {enum class FetchConstantType:uint32_t{kInvalidTexture,kInvalidVertex,kTexture,kVertex};
enum class DataDimension:uint32_t{k1D,k2DOrStacked,k3D,kCube};}
uint64_t fotograma_=1;bool TipoVolumen(uint16_t t){return t==8||t==13;}bool TipoCubo(uint16_t t){return t==9||t==14;}
uint32_t VaciaDe(uint16_t t){return TipoCubo(t)?2:TipoVolumen(t)?1:0;}void Avisar(int,const char*){}
'''
for name,body in [('current',guards),('old',old)]:
 cpp+='uint32_t '+name+'(const uint32_t* f,uint16_t tipo_shader){uint32_t ancho_out,alto_out;bool puntual;uint64_t valido_hasta;\n'+body+'\nreturn 99;}\n'
cpp+='''int main(){unsigned cases=0;uint32_t fetch[6]={0,0x131fd006,0x0059e4ff,0xa80c14,3,0x400};
// The real game's post-process dimension is 2D. Other fields remain unchanged.
fetch[5]=0x200;
if(old(fetch,12)!=0||current(fetch,12)!=99)std::abort();
for(unsigned upper=0;upper<65536;++upper)for(unsigned type=0;type<4;++type){
 fetch[0]=(upper<<2)|type;
 for(unsigned dim=0;dim<4;++dim)for(unsigned shader:{12u,13u,14u}){
  fetch[5]=dim<<9;
  bool expected=(type==0||type==2)&&dim!=0&&((dim==3)==(shader==14))&&(dim!=2||shader==13);
  if((current(fetch,uint16_t(shader))==99)!=expected)std::abort();++cases;
 }
}
std::printf("%u\\n",cases);}
'''
(work/'check.cpp').write_text(cpp)
args=['C:/BuildTools/VC/Tools/Llvm/x64/bin/clang-cl.exe','/nologo','/std:c++20','/EHsc','/O2','/I'+str(gpu),str(work/'check.cpp'),'/Fe:'+str(work/'check.exe')]
(work/'build.cmd').write_text('@echo off\ncd /d "%~dp0"\ncall "C:/BuildTools/VC/Auxiliary/Build/vcvars64.bat" >nul\n'+subprocess.list2cmdline(args)+'\n')
p=subprocess.run(['cmd.exe','/d','/c',str(work/'build.cmd')],capture_output=True,text=True);assert p.returncode==0,p.stdout+p.stderr
p=subprocess.run([str(work/'check.exe')],capture_output=True,text=True);assert p.returncode==0,p.stdout+p.stderr
report=dict(result='PASS',cases=int(p.stdout),pc_reference='UFC3MONS-main/app/common/main.cpp:ApplyRebornOptions',pc_reference_sha256=hashlib.sha256(pc).hexdigest(),
 pc_type0_override_present=True,production_guards_used=True,old_type0_empty_texture_reproduced=True,
 vertex_fetch_types_rejected=True,dimension_guards_preserved=True,helper_sha256=hashlib.sha256((gpu/'texture_fetch_policy.inc').read_bytes()).hexdigest(),actual_switch_fight_verified=False)
(root/'reports/texture-fetch-policy-host-candidate.json').write_text(json.dumps(report,indent=2));print(json.dumps(report,indent=2))
