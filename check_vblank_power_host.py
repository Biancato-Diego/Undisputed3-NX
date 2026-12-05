"""Execute the production loop with virtual clock, sleep and interrupt services."""
from pathlib import Path
import subprocess,json,hashlib
root=Path(__file__).resolve().parent;w=root/'build/vblank-power-0122';w.mkdir(exist_ok=True)
s=(root/'game/ports/switch/graphics/ufc3_gpu.cpp').read_text();a=s.index('  int VblankLoop() {');b=s.index('  int RingLoop()',a);body=s[a:b]
sleep='''      const auto remaining=next-Clock::now();
      if(remaining>Clock::duration::zero())
        rex::thread::Sleep(std::chrono::ceil<std::chrono::microseconds>(remaining));'''
assert sleep in body and 'milliseconds(1)' not in body
legacy=body.replace(sleep,'      rex::thread::Sleep(std::chrono::milliseconds(1));').replace('VblankLoop','LegacyLoop')
cpp=r'''
#include <chrono>
#include <atomic>
#include <algorithm>
#include <vector>
#include <cstdio>
#include <cstdlib>
#include <cstdint>
#include <cmath>
using namespace std::chrono;
int64_t now_ns=0,stop_ns=2000000000,cost_ns=0,pause_ns=0;unsigned sleeps=0;bool paused=false;float rate=60;
struct Clock{using duration=nanoseconds;static steady_clock::time_point now(){return steady_clock::time_point(nanoseconds(now_ns));}};
namespace rex::system{struct X_VIDEO_MODE{float refresh_rate;};}
namespace rex::kernel::xboxkrnl{void VdQueryVideoMode(rex::system::X_VIDEO_MODE*m){m->refresh_rate=rate;}}
std::atomic<bool>* running;
namespace rex::thread{template<class T>void Sleep(T d){
 // Match rex::thread::Sleep's microsecond service precision.
 auto n=duration_cast<microseconds>(d).count()*1000;if(n<=0||n>40000000)std::abort();
 now_ns+=n;++sleeps;
 if(pause_ns&&!paused&&now_ns>=500000000){now_ns+=pause_ns;paused=true;}
 if(now_ns>=stop_ns)running->store(false);
}}
struct Gpu{
 std::atomic<bool>active_{true};std::atomic<uint64_t>counter_{0},vblanks_{0};std::vector<int64_t>ticks;
 void Interrupt(int a,int b){if(a!=0||b!=2)std::abort();ticks.push_back(now_ns);now_ns+=cost_ns;}
'''+body+legacy+r'''
};
struct Result{unsigned wakes;uint64_t ticks;};
Result run(bool old,float hz,int64_t work,int64_t pause){
 now_ns=0;sleeps=0;paused=false;rate=hz;cost_ns=work;pause_ns=pause;
 Gpu g;running=&g.active_;if(old)g.LegacyLoop();else g.VblankLoop();
 if(g.counter_!=g.vblanks_||g.counter_!=g.ticks.size()||g.active_)std::abort();
 auto interval=duration_cast<nanoseconds>(duration<double>(1.0/double(hz))).count();
 if(!pause){
  for(size_t i=0;i<g.ticks.size();++i){
   auto late=g.ticks[i]-int64_t(i+1)*interval;
   if(late<0||late>(old?1000000:1000))std::abort();
  }
 }else{
  unsigned after=0;for(auto t:g.ticks)if(t>=900000000&&t<901000000)++after;
  if(after>1)std::abort(); // no replay of 400ms worth of missed interrupts
 }
 return {sleeps,g.counter_.load()};
}
int main(){
 unsigned cases=0;
 for(float hz:{50.f,59.94f,60.f})for(int64_t work:{0ll,500000ll,2000000ll})for(int64_t pause:{0ll,400000000ll}){
  auto old=run(true,hz,work,pause),current=run(false,hz,work,pause);
  if(std::abs(int64_t(old.ticks)-int64_t(current.ticks))>1||current.wakes>old.wakes/5)std::abort();
  printf("%.2f %lld %lld %u %u %llu %llu\n",hz,(long long)work,(long long)pause,old.wakes,current.wakes,(unsigned long long)old.ticks,(unsigned long long)current.ticks);++cases;
 }
 // Shutdown before start does not sleep or issue callbacks.
 Gpu stopped;stopped.active_=false;running=&stopped.active_;sleeps=0;stopped.VblankLoop();
 if(sleeps||stopped.counter_)std::abort();++cases;
 printf("cases %u\n",cases);
}
'''
(w/'test.cpp').write_text(cpp)
args=['C:/BuildTools/VC/Tools/Llvm/x64/bin/clang-cl.exe','/nologo','/std:c++20','/EHsc','/O2',str(w/'test.cpp'),'/Fe:'+str(w/'test.exe')]
(w/'build.cmd').write_text('@echo off\ncd /d "%~dp0"\ncall "C:/BuildTools/VC/Auxiliary/Build/vcvars64.bat" >nul\n'+subprocess.list2cmdline(args)+'\n')
p=subprocess.run(['cmd.exe','/d','/c',str(w/'build.cmd')],capture_output=True,text=True);assert p.returncode==0,p.stdout+p.stderr
p=subprocess.run([str(w/'test.exe')],capture_output=True,text=True,cwd=w);assert p.returncode==0,p.stdout+p.stderr
rows=[]
for line in p.stdout.splitlines()[:-1]:
 hz,work,pause,old,new,ot,nt=line.split();rows.append(dict(hz=float(hz),interrupt_cost_ns=int(work),pause_ns=int(pause),old_wakes=int(old),new_wakes=int(new),old_interrupts=int(ot),new_interrupts=int(nt)))
r=dict(result='PASS',version='0.122',cases=int(p.stdout.splitlines()[-1].split()[-1]),runs=rows,production_loop_executed=True,virtual_clock=True,interrupts_modeled=True,hardware_power_verified=False,original_interrupt_cadence_preserved=True,long_pause_rebase_preserved=True,shutdown_preserved=True,source_sha256=hashlib.sha256(body.encode()).hexdigest())
(root/'reports/vblank-power-host-0.122.json').write_text(json.dumps(r,indent=2));print(json.dumps(r,indent=2))
