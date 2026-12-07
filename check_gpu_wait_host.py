"""Run real WAIT_REG_MEM branches against a deterministic clock and completion model."""
from pathlib import Path
import subprocess,json,hashlib,argparse
parser=argparse.ArgumentParser();parser.add_argument('--version',default='0.116');version=parser.parse_args().version
root=Path(__file__).resolve().parent;w=root/'build/gpu-wait-host';w.mkdir(exist_ok=True)
source=(root/'game/ports/switch/graphics/ufc3_gpu.cpp').read_text();old=(root/'build/startup-symbols-0.114/ufc3_gpu.cpp').read_text()
def section(t):return t[t.index('      case xenos::PM4_WAIT_REG_MEM:'):t.index('      case xenos::PM4_REG_RMW:')]
compare=source[source.index('bool Compare('):source.index('// Register base of each SET_CONSTANT')]
prefix=r'''#include <chrono>
#include <atomic>
#include <array>
#include <unordered_map>
#include <cstdio>
#include <cstdlib>
#include <random>
struct Exit{};[[noreturn]]void svcExitProcess(){throw Exit{};}
struct Clock{using duration=std::chrono::nanoseconds;using time_point=std::chrono::time_point<Clock>;static inline int64_t ticks=0;static time_point now(){ticks+=100;return time_point(duration(ticks));}};
unsigned sleeps=0,yields=0;constexpr auto kWaitRegMemMax=std::chrono::milliseconds(200);
namespace rex{void FlushLogging(){}namespace graphics{constexpr unsigned XE_GPU_REG_COHER_STATUS_HOST=0x1E;}namespace thread{
void MaybeYield(){++yields;Clock::ticks+=1000;}void Sleep(std::chrono::microseconds v){++sleeps;Clock::ticks+=v.count()*1000;}}}
namespace xenos{constexpr unsigned PM4_WAIT_REG_MEM=1;}
#define REXLOG_INFO(...) ((void)0)
#define REXLOG_WARN(...) ((void)0)
struct Reader{std::array<uint32_t,4> v;unsigned at=0;uint32_t Read(){return v[at++];}};
struct Fields{std::atomic<bool> active_{true};unsigned waits_cut_short_=0,reg_mem_waits_=0;uint64_t reg_mem_wait_ns_=0;
 std::unordered_map<uint32_t,uint32_t> registers_;int64_t ready=0;uint32_t initial=0,final=1;
 uint32_t ReadMemory(uint32_t){return Clock::ticks>=ready?final:initial;}
 uint32_t Register(uint32_t p){if(p==rex::graphics::XE_GPU_REG_COHER_STATUS_HOST)return registers_[p];return ReadMemory(p);}
};
struct Baseline:Fields{void Run(Reader& data,unsigned count);};struct Candidate:Fields{void Run(Reader& data,unsigned count);};
'''
def method(name,t):return 'void '+name+'::Run(Reader& data,unsigned count){switch(1){'+section(t)+'}}'
main=r'''
void check(bool v){if(!v)std::abort();}
struct Result{bool stopped;int64_t finish;unsigned sleeps,yields;};
template<class T>Result run(int64_t ready,unsigned info,unsigned mask,bool active,unsigned initial,unsigned final,unsigned ref,unsigned count=5){
 T obj;obj.ready=ready;obj.active_=active;obj.initial=initial;obj.final=final;Reader reader{{info,0x100,ref,mask}};Clock::ticks=0;sleeps=yields=0;bool stopped=false;
 try{obj.Run(reader,count);}catch(Exit&){stopped=true;}return {stopped,Clock::ticks,sleeps,yields};
}
int main(){std::mt19937 rng(114);unsigned cases=0;uint64_t oldpolls=0,newpolls=0;
 for(unsigned i=0;i<1000;++i){unsigned comparison=i%8;unsigned initial=2,final=7,ref=7;
  if(comparison==1){initial=9;final=2;}if(comparison==2){initial=9;final=7;}if(comparison==4){initial=7;final=2;}if(comparison==6){initial=2;final=9;}
  unsigned info=comparison|(i%2?0x10:0);int64_t ready=(rng()%30000)*1000ll;bool active=i%13!=0;
  auto a=run<Baseline>(ready,info,~0u,active,initial,final,ref),b=run<Candidate>(ready,info,~0u,active,initial,final,ref);
  check(a.stopped==b.stopped);if(!b.stopped&&comparison!=7){check(b.finish>=ready&&b.finish<=ready+251000);}
  if(b.stopped&&active)check(b.finish>=200000000&&b.finish<=200251000);
  oldpolls+=a.sleeps;newpolls+=b.sleeps;++cases;
 }
 for(unsigned count=0;count<5;++count){auto r=run<Candidate>(100000000,0x13,~0u,true,0,1,1,count);check(!r.stopped&&r.sleeps==0);++cases;}
 // A masked comparison already satisfied must never sleep.
 auto done=run<Candidate>(10000000,0x13,0xFF,true,0x100,0x200,0);check(!done.stopped&&done.sleeps==0);++cases;
 // Typical 16ms pending wait: substantially fewer sleep syscalls, same completion.
 auto a=run<Baseline>(16000000,0x13,~0u,true,0,1,1),b=run<Candidate>(16000000,0x13,~0u,true,0,1,1);check(!a.stopped&&!b.stopped&&b.yields==0&&b.sleeps+b.yields<a.sleeps+a.yields);++cases;
 printf("%u %u %u %u %u %llu %llu\n",cases,a.sleeps,b.sleeps,a.yields,b.yields,(unsigned long long)oldpolls,(unsigned long long)newpolls);
}
'''
(w/'test.cpp').write_text('#include "'+(root/'game/ports/switch/graphics/performance_measurements.inc').as_posix()+'"\n'+prefix+compare+method('Baseline',old)+method('Candidate',source)+main)
args=['C:/BuildTools/VC/Tools/Llvm/x64/bin/clang-cl.exe','/nologo','/std:c++20','/EHsc','/O2','test.cpp','/Fe:test.exe'];cmd=w/'build.cmd';cmd.write_text('@echo off\ncd /d "%~dp0"\ncall "C:/BuildTools/VC/Auxiliary/Build/vcvars64.bat" >nul\n'+subprocess.list2cmdline(args)+'\n');p=subprocess.run(['cmd.exe','/d','/c',str(cmd)],capture_output=True,text=True);assert p.returncode==0,p.stdout+p.stderr
p=subprocess.run([str(w/'test.exe')],cwd=w,capture_output=True,text=True);assert p.returncode==0,p.stdout+p.stderr
cases,oldcalls,newcalls,oldyields,newyields,totalold,totalnew=map(int,p.stdout.split());r=dict(result='PASS',version=version+'.0',cases=cases,production_wait_reg_mem_executed=True,all_comparisons_timeout_cancel_and_short_packets=True,completion_latency_bound_ns=251000,typical_16ms_baseline_sleeps=oldcalls,typical_16ms_candidate_sleeps=newcalls,typical_16ms_baseline_yields=oldyields,typical_16ms_candidate_yields=newyields,total_baseline_sleeps=totalold,total_candidate_sleeps=totalnew,clock_sleep_and_memory_service_boundaries_modeled=True,source_sha256=hashlib.sha256((root/'game/ports/switch/graphics/ufc3_gpu.cpp').read_bytes()).hexdigest(),section_sha256=hashlib.sha256(section(source).encode()).hexdigest(),hardware_power_verified=False)
(root/('reports/gpu-wait-host-'+version+'.json')).write_text(json.dumps(r,indent=2));print(json.dumps(r,indent=2))
