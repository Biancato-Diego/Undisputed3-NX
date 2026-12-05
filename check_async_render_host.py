"""Run the production notification primitive with concurrent producers/consumer."""
from pathlib import Path
import subprocess,json,hashlib,argparse
parser=argparse.ArgumentParser();parser.add_argument("--version",default="0.117");version=parser.parse_args().version
root=Path(__file__).resolve().parent
w=root/'build/async-render-0.116';w.mkdir(exist_ok=True)
cpp=r'''
#include "async_present.inc"
#include <thread>
#include <atomic>
#include <cstdio>
#include <cstdlib>
#include <vector>
using ufc3::gpu::FrameReady;
void check(bool x){if(!x)std::abort();}
int main(){
  unsigned checks=0;
  FrameReady q;
  check(q.Wait()==FrameReady::Result::Timeout);++checks;
  for(int n=0;n<10000;++n)q.Publish();
  check(q.Wait()==FrameReady::Result::Ready);++checks;
  auto s=q.TakeStats();check(s.published==10000&&s.consumed==1);++checks;
  check(q.Wait()==FrameReady::Result::Timeout);++checks;
  // Publication before wait, during wait, and while the display is busy.
  for(int n=0;n<100;++n){
    std::thread p([&]{std::this_thread::sleep_for(std::chrono::microseconds(100));q.Publish();});
    bool ready=false;
    for(int i=0;i<100&&!ready;++i)ready=q.Wait()==FrameReady::Result::Ready;
    p.join();check(ready);++checks;
  }
  q.TakeStats();
  std::atomic<unsigned> finished{0};
  std::vector<std::thread> producers;
  for(unsigned p=0;p<4;++p)producers.emplace_back([&]{
    for(unsigned i=0;i<25000;++i){q.Publish();if(i%17==0)std::this_thread::yield();}
    finished.fetch_add(1);q.Publish();
  });
  while(finished.load()!=4)q.Wait();
  for(auto& p:producers)p.join();
  q.Wait();s=q.TakeStats();check(s.published==100004&&s.consumed>0&&s.consumed<=s.published);++checks;
  FrameReady stopped;std::atomic<bool> exited{false};
  std::thread consumer([&]{for(;;)if(stopped.Wait()==FrameReady::Result::Stopped){exited=true;break;}});
  stopped.Stop();consumer.join();check(exited);++checks;
  stopped.Publish();check(stopped.Wait()==FrameReady::Result::Stopped);++checks;
  auto end=stopped.TakeStats();check(end.published==0);++checks;
  std::printf("%u %llu %llu\n",checks,(unsigned long long)s.published,(unsigned long long)s.consumed);
}
'''
(w/'test.cpp').write_text(cpp)
args=['C:/BuildTools/VC/Tools/Llvm/x64/bin/clang-cl.exe','/nologo','/std:c++20','/EHsc','/O2','/I'+str(root/'game/ports/switch/graphics'),str(w/'test.cpp'),'/Fe:'+str(w/'test.exe')]
(w/'build.cmd').write_text('@echo off\ncd /d "%~dp0"\ncall "C:/BuildTools/VC/Auxiliary/Build/vcvars64.bat" >nul\n'+subprocess.list2cmdline(args)+'\n')
p=subprocess.run(['cmd.exe','/d','/c',str(w/'build.cmd')],capture_output=True,text=True)
assert p.returncode==0,p.stdout+p.stderr
runs=[]
for n in range(5):
    p=subprocess.run([str(w/'test.exe')],capture_output=True,text=True,timeout=45)
    assert p.returncode==0,p.stdout+p.stderr
    checks,published,consumed=map(int,p.stdout.split());runs.append(dict(checks=checks,published=published,consumed=consumed))
gpu=(root/'game/ports/switch/graphics/ufc3_gpu.cpp').read_text()
present=(root/'game/ports/switch/graphics/presentador_switch.cpp').read_text()
assert 'if (published && async_present_) frame_ready_.Publish();' in gpu
assert 'frame_ready_.Stop();' in gpu and 'async_render_off.flag' in gpu
assert 'dkFenceWait(&s.last_read' in present and 'dkCmdBufSignalFence(c, &salidas_[indice].last_read, true)' in present
scan=present[present.index('  PaintResult PaintAndPresentImpl('):]
assert scan.index('dkCmdBufSignalFence')<scan.index('nucleo_.TerminarTrabajo();')<scan.index('slot_lock.unlock()')
main=(root/'runtime/startup_probe_main.cpp').read_text()
loop=main[main.index('Title controls: Plus=Start'):main.index('            svcExitProcess();',main.index('Title controls: Plus=Start'))]
assert 'rex::thread::Sleep(10ms)' not in loop
report=dict(result='PASS',version=version,runs=runs,actual_production_notification_executed=True,
    coalescing_and_stop_verified=True,output_slot_consumer_fence_required=True,
    source_sha256=hashlib.sha256((root/'game/ports/switch/graphics/async_present.inc').read_bytes()).hexdigest(),
    hardware_execution='PENDING',simulation_decoupling_implemented=False)
(root/('reports/async-render-host-'+version+'.json')).write_text(json.dumps(report,indent=2));print(json.dumps(report,indent=2))
