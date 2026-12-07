from pathlib import Path
import subprocess,json,hashlib
root=Path(__file__).resolve().parent;w=root/'build/fps-counter-0122';w.mkdir(exist_ok=True)
(w/'test.cpp').write_text(r"""
#include "overlay_geometry.inc"
#include <cstdio>
#include <cstdlib>
#include <cmath>
using ufc3::gpu::fps::Counter;
void check(bool x){if(!x)std::abort();}
int main(){
 unsigned cases=0;
 for(unsigned rate:{15u,20u,24u,25u,30u,40u,50u,60u,90u,120u}){
  Counter c;c.Record(0);check(c.Tenths()==-1);
  for(unsigned i=1;i<=rate*3;++i)c.Record(uint64_t(i)*1000000000ull/rate);
  check(c.Tenths()==int(rate*10));++cases;
 }
 Counter c;c.Record(0);for(unsigned i=1;i<=30;++i)c.Record(uint64_t(i)*1000000000ull/30);check(c.Tenths()==300);
 c.Record(7000000001ull);check(c.Tenths()==-1);++cases;
 for(unsigned i=1;i<=60;++i)c.Record(7000000001ull+uint64_t(i)*1000000000ull/60);
 check(c.Tenths()==600);c.Record(1);check(c.Tenths()==-1);++cases;
 Counter delayed;delayed.Record(0);for(unsigned i=1;i<=30;++i)delayed.Record(uint64_t(i)*20000000ull);delayed.Record(1000000000ull);
 check(delayed.Tenths()==310);++cases;
 using namespace ufc3::gpu;
 for(unsigned rate:{0u,30u,60u,120u}){
  fps::counter=Counter{};fps::counter.Record(0);
  if(rate)for(unsigned i=1;i<=rate;++i)fps::counter.Record(uint64_t(i)*1000000000ull/rate);
  overlay::visible=false;const auto& g=overlay::FpsGeometry();check(!g.empty()&&g.size()%6==0&&g.size()*sizeof(overlay::Vertex)<100000);
  for(const auto& p:g){float x=(p.x+1)*640,y=(1-p.y)*360;check(std::isfinite(x)&&std::isfinite(y)&&x>=11.99f&&x<=122.01f&&y>=11.99f&&y<=34.01f);}
  if(rate==60){FILE*f=std::fopen("hud.bin","wb");check(f);check(std::fwrite(g.data(),sizeof(overlay::Vertex),g.size(),f)==g.size());check(std::fclose(f)==0);}
  const auto* storage=g.data();const auto size=g.size();const auto& cached=overlay::FpsGeometry();check(cached.data()==storage&&cached.size()==size);++cases;
 }
 printf("%u\n",cases);
}
""")
args=['C:/BuildTools/VC/Tools/Llvm/x64/bin/clang-cl.exe','/nologo','/std:c++20','/EHsc','/O2','/I'+str(root/'game/ports/switch/graphics'),str(w/'test.cpp'),'/Fe:'+str(w/'test.exe')]
(w/'build.cmd').write_text('@echo off\ncd /d "%~dp0"\ncall "C:/BuildTools/VC/Auxiliary/Build/vcvars64.bat" >nul\n'+subprocess.list2cmdline(args)+'\n')
p=subprocess.run(['cmd.exe','/d','/c',str(w/'build.cmd')],capture_output=True,text=True);assert p.returncode==0,p.stdout+p.stderr
p=subprocess.run([str(w/'test.exe')],capture_output=True,text=True,cwd=w);assert p.returncode==0,p.stdout+p.stderr
r=dict(result='PASS',cases=int(p.stdout),production_counter_and_geometry_executed=True,producer_frame_rate_not_simulation_rate=True,nominal_window_seconds=1,top_left_pixels=[12,12],pixel_bounds_checked=True,geometry_reused_between_value_changes=True,source_sha256=hashlib.sha256((root/'game/ports/switch/graphics/fps_counter.inc').read_bytes()).hexdigest(),hardware_display_verified=False)
(root/'reports/fps-counter-host-0.122.json').write_text(json.dumps(r,indent=2));print(json.dumps(r,indent=2))
