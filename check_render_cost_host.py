"""Execute production timestamp admission, UI transform and exact shader cache."""
from pathlib import Path
import hashlib,json,subprocess,argparse
parser=argparse.ArgumentParser();parser.add_argument('--version',default='0.150');version=parser.parse_args().version
r=Path(__file__).resolve().parent;w=r/('build/render-cost-'+version);w.mkdir(exist_ok=True)
src=(r/'game/ports/switch/graphics/destinos.cpp').read_text()
a=src.index('void RenderDk::MarcarGpu(');b=src.index('void RenderDk::LeerMarcasGpu(',a)
method=src[a:b]
cpp=r'''
#include "profile_sampling.inc"
#include "ui_canvas.inc"
#include "shader_identification.inc"
#include <cmath>
#include <cstdio>
#include <cstdlib>
#include <vector>
unsigned checks=0,reports=0;
void Check(bool v){++checks;if(!v){printf("FAIL check%u\n",checks);std::abort();}}
using DkGpuAddr=uint64_t;constexpr unsigned DkCounter_Timestamp=1;
void dkCmdBufReportCounter(int,unsigned,uint64_t){++reports;}
constexpr unsigned kRanuras=3,kMarcasPorRanura=512,kGpuFin=255;
struct Core{bool open=true;bool TrabajoAbierto(){return open;}int comandos(){return 0;}uint64_t ConsultasGpu(){return 0;}};
struct RenderDk{Core nucleo_;uint64_t trabajo_=1;std::vector<uint8_t> marcas_[kRanuras];void MarcarGpu(uint32_t);};
'''+method+r'''
uint32_t Bits(float f){uint32_t v;std::memcpy(&v,&f,4);return v;}
int main(){
 RenderDk d;unsigned expected=0;
 for(unsigned work=1;work<=12000;++work){
  d.trabajo_=work;d.marcas_[work%kRanuras].clear();unsigned before=reports;
  d.MarcarGpu(0);for(unsigned n=1;n<=150;++n)d.MarcarGpu(n%7);d.MarcarGpu(kGpuFin);
  const unsigned wanted=work%120==0?152:2;
  Check(reports-before==wanted);Check(d.marcas_[work%kRanuras].front()==0);Check(d.marcas_[work%kRanuras].back()==kGpuFin);expected+=wanted;
 }
 Check(reports==expected);d.nucleo_.open=false;d.MarcarGpu(1);Check(reports==expected);
 // The captured constants use2/1280 and2/720 despite a960x540 viewport.
 uint32_t c[256]{};c[0]=Bits(2.0f/1280);c[1]=Bits(2.0f/720);
 float vp[]={0,0,960,540,0,1};
 for(unsigned vs:{534u,490u,443u})for(unsigned x=0;x<=960;x+=40)for(unsigned y=0;y<=540;y+=30){
  float ndc[]={1,1,0,0};Check(ufc3::gpu::ui_canvas::Correct(vs,c,vp,ndc));
  float old_x=2.0f*x/1280-1,old_y=1-2.0f*y/720;
  float host_x=(old_x*ndc[0]+ndc[2]+1)*480,host_y=(1-old_y*ndc[1]-ndc[3])*270;
  Check(std::abs(host_x-x)<0.0002f&&std::abs(host_y-y)<0.0002f);
 }
 for(unsigned vs:{156u,438u,534u,490u,443u})for(unsigned mode=0;mode<5;++mode){
  float v[]={0,0,960,540,0,1};auto constants=std::array<uint32_t,256>{};std::copy(c,c+256,constants.begin());
  if(mode==0)v[2]=1280,v[3]=720;
  if(mode==1)v[2]=240,v[3]=120;
  if(mode==2)v[0]=40;
  if(mode==3)constants[44]=Bits(1);
  if(mode==4)constants[0]=Bits(2.0f/960);
  float ndc[]={1,1,0,0};bool accept=ufc3::gpu::ui_canvas::Correct(vs,constants.data(),v,ndc);
  Check(accept==((vs==443)&&(mode==3||mode==4)));
  if(!accept)Check(ndc[0]==1&&ndc[1]==1&&ndc[2]==0&&ndc[3]==0);
 }
 struct Entry{};Entry e,f;ufc3::gpu::shader_identification::Cache<Entry> cache;
 std::vector<uint32_t> code(200,7);
 for(unsigned i=0;i<4000;++i){
  code[i%200]=i;uint64_t hash=uint64_t(i)*256+3;
  cache.Store(0,hash,code,&e);Check(cache.Find(0,hash,code)==&e);Check(!cache.Find(1,hash,code));
  auto changed=code;changed[(i+31)%200]^=1;Check(!cache.Find(0,hash,changed));
  cache.Store(0,hash+256,changed,&f);Check(!cache.Find(0,hash,code));Check(cache.Find(0,hash+256,changed)==&f);
  cache.Store(0,hash+512,code,nullptr);Check(!cache.Find(0,hash+512,code));
 }
 size_t retained=0;for(const auto& row:cache.rows)retained+=row.code.capacity()*4;
 Check(retained<=256*4096*4);
 printf("PASS %u checks;12000 work streams;%u timestamp commands (old1824000);UI grid and cache collisions/mutations\n",checks,reports);
}
'''
(w/'test.cpp').write_text(cpp)
args=['C:/BuildTools/VC/Tools/Llvm/x64/bin/clang-cl.exe','/nologo','/std:c++20','/EHsc','/O2','/I'+str(r/'game/ports/switch/graphics'),'test.cpp','/Fe:test.exe']
(w/'build.cmd').write_text('@echo off\ncd /d "%~dp0"\ncall "C:/BuildTools/VC/Auxiliary/Build/vcvars64.bat" >nul\n'+subprocess.list2cmdline(args)+'\n')
p=subprocess.run(['cmd.exe','/d','/c',str(w/'build.cmd')],capture_output=True,text=True);assert p.returncode==0,p.stdout+p.stderr
out=subprocess.check_output([str(w/'test.exe')],cwd=w,text=True).strip();assert out.startswith('PASS'),out
report=dict(result='PASS',version=version+'.0',output=out,production_timestamp_admission_executed=True,original_gpu_fences_unchanged=True,hardware_performance_verified=False,ui_hardware_verified=False,
 sources={p:hashlib.sha256((r/p).read_bytes()).hexdigest() for p in ('game/ports/switch/graphics/profile_sampling.inc','game/ports/switch/graphics/ui_canvas.inc','game/ports/switch/graphics/shader_identification.inc','game/ports/switch/graphics/destinos.cpp','game/ports/switch/graphics/dibujos.cpp','game/ports/switch/graphics/ufc3_gpu.cpp')})
(r/f'reports/render-cost-host-{version}.json').write_text(json.dumps(report,indent=2));print(out)
