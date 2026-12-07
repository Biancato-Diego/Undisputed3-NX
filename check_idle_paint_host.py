"""Run the production Paint method with only notification, clock and display modeled."""
from pathlib import Path
import subprocess,json,hashlib,argparse
parser=argparse.ArgumentParser();parser.add_argument('--version',default='0.139');version=parser.parse_args().version
root=Path(__file__).resolve().parent;w=root/'build/idle-paint-0124';w.mkdir(exist_ok=True)
s=(root/'game/ports/switch/graphics/ufc3_gpu.cpp').read_text();a=s.index('  void Paint() {');b=s.index('\n  bool has_presentation()',a);body=s[a:b].replace('  void Paint() {','void Gpu::Paint() {',1)
cpp=r'''
#include "idle_paint.inc"
#include "overlay_state.inc"
#include "material_capture.inc"
#include <chrono>
#include <cstdio>
#include <cstdlib>
uint64_t now_ns=0;unsigned legacy_sleeps=0;
struct Clock {static auto now(){return std::chrono::steady_clock::time_point(std::chrono::nanoseconds(now_ns));}};
namespace rex::thread{template<class T>void Sleep(T){++legacy_sleeps;}}
struct FrameReady{enum class Result{Ready,Timeout,Stopped};Result result=Result::Timeout;unsigned waits=0;Result Wait(){++waits;return result;}};
struct Presenter{unsigned paints=0;void PaintFromUIThread(bool){++paints;}};
struct Gpu{Presenter* presenter_;bool async_present_=true;FrameReady frame_ready_;ufc3::gpu::IdlePaintGate idle_paint_;void Paint();};
void check(bool x){if(!x)std::abort();}
'''
main=r'''
int main(){
 unsigned cases=0;Presenter display;Gpu gpu{&display};
 // Initial connection is serviced even before the first guest picture.
 now_ns=0;gpu.Paint();check(display.paints==1);++cases;
 for(unsigned i=1;i<=99;++i){now_ns=i*10000000ull;gpu.Paint();check(display.paints==1);++cases;}
 now_ns=1000000000ull;gpu.Paint();check(display.paints==2);++cases;
 for(unsigned rate:{30u,60u}){
  Presenter screen;Gpu g{&screen};now_ns=0;g.Paint();
  for(unsigned i=1;i<=rate*5;++i){
   now_ns=uint64_t(i)*1000000000ull/rate;g.frame_ready_.result=FrameReady::Result::Ready;g.Paint();
   check(screen.paints==i+1);++cases;
   now_ns+=10000000;g.frame_ready_.result=FrameReady::Result::Timeout;g.Paint();check(screen.paints==i+1);++cases;
  }
  auto st=g.idle_paint_.TakeStats();check(st.fresh==rate*5&&st.idle==1&&st.skipped==rate*5);++cases;
 }
 unsigned old=display.paints;gpu.frame_ready_.result=FrameReady::Result::Stopped;gpu.Paint();check(display.paints==old);++cases;
 gpu.frame_ready_.result=FrameReady::Result::Timeout;now_ns=1;gpu.Paint();check(display.paints==old+1);++cases;
 Presenter legacy;Gpu previous{&legacy};previous.async_present_=false;previous.Paint();check(legacy.paints==1&&legacy_sleeps==1);++cases;
 Gpu missing{nullptr};missing.Paint();check(missing.frame_ready_.waits==0);++cases;
 // Manual capture is off normally and consumes one event, never a continuous dump.
 using namespace ufc3::gpu::capture;enabled=false;requested=0;armed=false;
 check(Poll()==0);++cases;
 for(unsigned i=1;i<=4;++i){RequestManual();RequestManual();check(Poll()==i);check(Poll()==0);++cases;}
 RequestManual();check(Poll()==5&&requested==5&&!enabled);++cases;
 MaterialBudget budget;check(budget.Admit(1,123));check(!budget.Admit(1,123));check(budget.Commit(8*1024*1024));
 check(!budget.Admit(1,124));check(!budget.Commit(1));check(budget.Admit(2,124));++cases;
 MaterialBudget count;for(unsigned i=0;i<512;++i){check(count.Admit(1,i));++cases;}check(!count.Admit(1,9999));++cases;
 std::string hex;HexWord(hex,0x0123ABCD);check(hex=="0123ABCD,");++cases;
 requested=0;manual_requested=false;ufc3::gpu::overlay::visible=false;ufc3::gpu::overlay::Input input;
 const uint64_t chord=(1ull<<2)|(1ull<<10)|ufc3::gpu::overlay::kZL|ufc3::gpu::overlay::kZR;
 check(input.Poll(chord,1));check(Poll()==1);check(input.Poll(chord,2000));check(Poll()==0);++cases;
 input.Poll(0,2001);input.Poll(0,2002);check(!input.Poll(1ull<<2,2003));check(Poll()==0);++cases;
 printf("%u\n",cases);
}
'''
(w/'test.cpp').write_text(cpp+body+main)
args=['C:/BuildTools/VC/Tools/Llvm/x64/bin/clang-cl.exe','/nologo','/std:c++20','/O2','/EHsc','/I'+str(root/'game/ports/switch/graphics'),str(w/'test.cpp'),'/Fe:'+str(w/'test.exe')]
(w/'build.cmd').write_text('@echo off\ncd /d "%~dp0"\ncall "C:/BuildTools/VC/Auxiliary/Build/vcvars64.bat" >nul\n'+subprocess.list2cmdline(args)+'\n')
p=subprocess.run(['cmd.exe','/d','/c',str(w/'build.cmd')],capture_output=True,text=True);assert p.returncode==0,p.stdout+p.stderr
p=subprocess.run([str(w/'test.exe')],capture_output=True,text=True,cwd=w);assert p.returncode==0,p.stdout+p.stderr
r=dict(result='PASS',cases=int(p.stdout),production_paint_method_executed=True,new_frames_not_skipped=True,
 startup_paint_preserved=True,idle_surface_recovery_seconds=1,legacy_fallback_preserved=True,
 manual_capture_bounded_and_latched=True,material_metadata_bounded=True,
 paint_source_sha256=hashlib.sha256(body.encode()).hexdigest(),
 source_sha256={n:hashlib.sha256((root/'game/ports/switch/graphics'/n).read_bytes()).hexdigest() for n in ('idle_paint.inc','render_capture.inc','material_capture.inc')},
 battery_savings_measured=False,green_skin_fixed=False)
(root/('reports/idle-paint-host-'+version+'.json')).write_text(json.dumps(r,indent=2));print(json.dumps(r,indent=2))
