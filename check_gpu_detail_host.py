"""Capture-backed opening/backdrop distinction and three-frame GPU budget."""
from pathlib import Path
import subprocess,json,hashlib,re
r=Path(__file__).resolve().parent;w=r/'build/gpu-detail-host';w.mkdir(exist_ok=True)
s=(r/'game/ports/switch/graphics/destinos.cpp').read_text();a=s.index('void RenderDk::PerfilAlCambiarDeFotograma()');b=s.index('\nvoid RenderDk::InformeDelPerfil()',a);method=s[a:b]
cpp=r'''
#include <cstdint>
#include <atomic>
#include <vector>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <cmath>
#include "ui_canvas.inc"
int nfsmw_dk_perfil_gpu_s=20;
#define REXCVAR_GET(x) (x)
#define REXCVAR_SET(x,y) ((x)=(y))
namespace deko{uint64_t now=100000000000ull;uint64_t AhoraNs(){return now;}}
namespace ufc3::gpu::overlay{std::atomic<uint32_t>active_fps_target{60};}
struct Core{bool open=false,done=false;bool TrabajoAbierto(){return open;}bool TrabajoTerminado(uint64_t){return done;}};
struct RenderDk{
 bool perfil_bloque_=true,perfilando_=false,perfil_pendiente_=false;
 uint32_t perfil_informes_=0;uint64_t perfil_ns_=0,perfil_trabajo_=5,trabajo_=6,fotograma_=10,dibujos_ultimo_fotograma_=1100,perfil_fotograma_=0;
 Core nucleo_;std::vector<int>perfil_marcas_;
 unsigned reports=0;void InformeDelPerfil(){++reports;}
 void PerfilAlCambiarDeFotograma();
};
unsigned checks=0;void check(bool v){++checks;if(!v)std::abort();}
uint32_t bits(float f){uint32_t u;std::memcpy(&u,&f,4);return u;}
'''
main=r'''
int main(){
 using namespace ufc3::gpu::ui_canvas;
 uint32_t c[1024]{};c[0]=bits(2.f/1280);c[1]=bits(2.f/720);
 float vp[]={0,0,960,540,0,1};
 for(unsigned ps:{385u,484u})for(unsigned depth:{0x00700530u,0x00700734u,0x00700736u})for(bool bound:{false,true}){
  float n[]={1,1,0,0};check(!Correct(211,c,vp,n));
  const bool yes=CorrectBackground(211,ps,depth,bound,c,vp,n);
  check(yes==(ps==484&&!(depth&2)&&!bound));
  if(!yes)check(n[0]==1&&n[1]==1&&n[2]==0&&n[3]==0);
 }
 // Actual presentation signature maps the complete540p pixel grid; openings
 // with depth test/attachment remain untouched. The pixel-coordinate PS385
 // submission selectors are intentionally admitted by the same basis guard.
 for(unsigned x=0;x<=960;x+=40)for(unsigned y=0;y<=540;y+=30){
  float n[]={1,1,0,0};check(CorrectBackground(211,484,0x00700530,false,c,vp,n));
  const float hx=((2.f*x/1280-1)*n[0]+n[2]+1)*480;
  const float hy=(1-(1-2.f*y/720)*n[1]-n[3])*270;
  check(std::abs(hx-x)<.0002f&&std::abs(hy-y)<.0002f);
 }
 RenderDk d;
 for(unsigned i=0;i<3;++i){
  nfsmw_dk_perfil_gpu_s=20;d.dibujos_ultimo_fotograma_=100;d.PerfilAlCambiarDeFotograma();check(!d.perfilando_);
  d.dibujos_ultimo_fotograma_=1100;ufc3::gpu::overlay::active_fps_target=30;d.PerfilAlCambiarDeFotograma();check(!d.perfilando_);
  ufc3::gpu::overlay::active_fps_target=60;d.PerfilAlCambiarDeFotograma();check(d.perfilando_);
  d.perfil_marcas_.push_back(1);d.nucleo_.done=false;d.PerfilAlCambiarDeFotograma();check(d.perfil_pendiente_&&d.reports==i);
  d.nucleo_.done=true;d.PerfilAlCambiarDeFotograma();check(!d.perfil_pendiente_&&d.reports==i+1&&!d.perfilando_);
  deko::now+=21000000000ull;
 }
 check(d.perfil_informes_==3&&nfsmw_dk_perfil_gpu_s==0);
 for(unsigned i=0;i<1000;++i){d.PerfilAlCambiarDeFotograma();check(!d.perfilando_&&d.reports==3);}
 printf("%u\n",checks);
}
'''
(w/'test.cpp').write_text(cpp+method+main)
args=['C:/BuildTools/VC/Tools/Llvm/x64/bin/clang-cl.exe','/nologo','/std:c++20','/EHsc','/O2','/I'+str(r/'game/ports/switch/graphics'),str(w/'test.cpp'),'/Fe:'+str(w/'test.exe')]
(w/'build.cmd').write_text('@echo off\ncd /d "%~dp0"\ncall "C:/BuildTools/VC/Auxiliary/Build/vcvars64.bat" >nul\n'+subprocess.list2cmdline(args)+'\n')
p=subprocess.run(['cmd.exe','/d','/c',str(w/'build.cmd')],capture_output=True,text=True);assert not p.returncode,p.stdout+p.stderr
p=subprocess.run([str(w/'test.exe')],capture_output=True,text=True);assert not p.returncode,p.stdout+p.stderr
# Check signatures from all five real material captures, never infer solely
# from a shader number shared by the opening movies and the backdrop.
fixtures=[]
for folder in ['0.133','0.134']:
 for path in (r/'reports'/('hardware-'+folder)).glob('draws_c*.txt'):
  for line in path.read_text().splitlines():
   if line.startswith('  d') and 'VS n211 ' in line:
    ps=int(re.search(r'PS n(\d+)',line)[1]);z=int(re.search(r' z ([0-9A-F]+)',line)[1],16);bound=' z0=' in line
    expected=folder=='0.133';assert (ps==484 and not(z&2) and not bound)==expected
    fixtures.append({'file':str(path.relative_to(r)),'ps':ps,'depth':z,'depth_bound':bound,'apply':expected})
assert len(fixtures)==5
assert 'const bool repetir = false;' in (r/'game/ports/switch/graphics/dibujos.cpp').read_text()
proof=dict(result='PASS',checks=int(p.stdout),capture_fixtures=fixtures,original_draws_only=True,max_detail_frames=3,only_after_gpu_fence=True,normal_mode_no_gpu_profile=True,hardware_skin_and_fps_verified=False,sources={n:hashlib.sha256((r/n).read_bytes()).hexdigest()for n in ['prepare_gpu_detail.py','game/ports/switch/graphics/ui_canvas.inc','game/ports/switch/graphics/dibujos.cpp','game/ports/switch/graphics/destinos.cpp','game/ports/switch/graphics/ufc3_gpu.cpp']})
(r/'reports/gpu-detail-host-0.150.json').write_text(json.dumps(proof,indent=2));print(json.dumps(proof,indent=2))
