"""Execute the actual sampling critical section against native-call failure shells."""
from pathlib import Path
import argparse,subprocess,hashlib,json
parser=argparse.ArgumentParser();parser.add_argument('--version',default='0.110');args=parser.parse_args()
root=Path(__file__).resolve().parent;work=root/'build/cpu-sampling-host';work.mkdir(exist_ok=True)
source=(root/'game/ports/switch/threading_switch.cpp').read_text()
body=source[source.index('extern "C" size_t Ufc3SampleCpu('):source.index('void MaybeYield()')]
cpp=r'''
#include <cstdint>
#include <cstddef>
#include <memory>
#include <vector>
#include <mutex>
#include <random>
#include <cstdio>
#include <cstdlib>
#include "cpu_sampling_api.inc"
using Handle=unsigned;using Result=unsigned;
using u64=uint64_t;
enum {InfoType_ThreadTickCount=25,InfoType_ThreadTickCountDeprecated=0x123456};
Result svcGetInfo(u64* ticks,unsigned kind,Handle h,uint64_t){if(h%11==0||(h%7==0&&kind==25))return 1;*ticks=100000+h;return 0;}
bool R_FAILED(Result r){return r!=0;}bool R_SUCCEEDED(Result r){return !r;}
enum {ThreadActivity_Paused=1,ThreadActivity_Runnable=0};
struct ThreadContext{struct {uint64_t x;}pc;uint64_t lr;};
struct Native{Handle handle;};
struct State{Native storage{},*native=&storage;bool started=true,suspended=false,kernel_paused=false,exited=false,closed=false;uint64_t id=0;};
struct Hub {std::mutex mutex;std::vector<std::shared_ptr<State>>threads;};
Hub hub;Hub& Sync(){return hub;}
bool paused[33]{},pause_fail[33]{},context_fail[33]{};
void check(bool b){if(!b)std::abort();}
Result svcSetThreadActivity(Handle h,unsigned activity){
 check(h>0&&h<=32);auto&s=*hub.threads[h-1];
 if(activity==ThreadActivity_Paused){check(s.started&&!s.suspended&&!s.kernel_paused&&!s.exited&&!s.closed&&!paused[h]);if(pause_fail[h])return 7;paused[h]=true;}
 else {check(paused[h]);paused[h]=false;}
 return 0;
}
Result svcGetThreadContext3(ThreadContext*c,Handle h){check(paused[h]);if(context_fail[h])return 9;c->pc.x=0x1000+h;c->lr=0x2000+h;return 0;}
'''+body+r'''
int main(){
 for(unsigned i=1;i<=32;++i){auto s=std::make_shared<State>();s->storage.handle=i;s->id=1000+i;hub.threads.push_back(s);}
 std::mt19937 rng(110);size_t cursor=0;
 for(unsigned test=0;test<20000;++test){
  for(unsigned h=1;h<=32;++h){auto&s=*hub.threads[h-1];s.native=(rng()%8)?&s.storage:nullptr;s.started=rng()%5;s.suspended=rng()%7==0;s.kernel_paused=rng()%9==0;s.exited=rng()%7==0;s.closed=rng()%13==0;pause_fail[h]=rng()%11==0;context_fail[h]=rng()%5==0;}
  const size_t cap=rng()%5;std::vector<uint64_t> expected;
  if(cap)for(size_t tried=0;tried<hub.threads.size()&&expected.size()<cap;++tried){if(cursor>=hub.threads.size())cursor=0;const auto&s=*hub.threads[cursor++];const auto h=s.storage.handle;
   if(!s.native||!s.started||s.suspended||s.kernel_paused||s.exited||s.closed||pause_fail[h]||context_fail[h])continue;expected.push_back(s.id);}
  Ufc3CpuSample output[6];for(auto&o:output)o={0xABCD,0xABCD,0xABCD,0xABCD};
  check(Ufc3SampleCpu(output,cap)==expected.size());
  for(size_t i=0;i<expected.size();++i){check(output[i].tid==expected[i]);const auto h=expected[i]-1000;check(output[i].pc==0x1000+h&&output[i].lr==0x2000+h);check(output[i].cpu_ticks==(h%11==0?UINT64_MAX:100000+h));}
  for(size_t i=expected.size();i<6;++i)check(output[i].tid==0xABCD&&output[i].pc==0xABCD&&output[i].lr==0xABCD&&output[i].cpu_ticks==0xABCD);
  for(bool p:paused)check(!p);
 }
 check(Ufc3SampleCpu(nullptr,2)==0);printf("20000 cases PASS\n");
}
'''
(work/'test.cpp').write_text(cpp)
cmd=['C:/BuildTools/VC/Tools/Llvm/x64/bin/clang-cl.exe','/nologo','/std:c++20','/EHsc','/O2','/I'+str(root/'game/ports/switch'),str(work/'test.cpp'),'/Fe:'+str(work/'test.exe')]
(work/'build.cmd').write_text('@echo off\ncall "C:/BuildTools/VC/Auxiliary/Build/vcvars64.bat" >nul\n'+subprocess.list2cmdline(cmd)+'\n')
p=subprocess.run(['cmd.exe','/d','/c',str(work/'build.cmd')],capture_output=True,text=True);assert p.returncode==0,p.stdout+p.stderr
out=subprocess.check_output([str(work/'test.exe')],text=True);assert '20000 cases PASS' in out
sampler=root/'game/ports/switch/cpu_sampling_switch.inc';t=sampler.read_text()
assert 'tick<1024' in t and 'svcSleepThread(8000000)' in t and 'std::min(size_t(2)' in t
report=dict(result='PASS',version=args.version+'.0',cases=20000,actual_sampling_critical_section_executed=True,
 failed_context_capture_still_resumed=True,guest_suspended_threads_excluded=True,output_capacity_and_canaries_preserved=True,
 bounded_once_per_launch=True,thread_source_sha256=hashlib.sha256((root/'game/ports/switch/threading_switch.cpp').read_bytes()).hexdigest(),
 sampler_sha256=hashlib.sha256(sampler.read_bytes()).hexdigest(),api_sha256=hashlib.sha256((root/'game/ports/switch/cpu_sampling_api.inc').read_bytes()).hexdigest(),horizon_sampling_hardware_verified=False)
(root/('reports/cpu-sampling-host-'+args.version+'.json')).write_text(json.dumps(report,indent=2));print(json.dumps(report,indent=2))
