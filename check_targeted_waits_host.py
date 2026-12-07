"""Run production wait dispatcher/Await on real host threads, compared with 0.112."""
from pathlib import Path
import subprocess,json,hashlib
root=Path(__file__).resolve().parent;out=root/'build/targeted-waits-host';out.mkdir(exist_ok=True)
source=(root/'game/ports/switch/threading_switch.cpp').read_text()
prefix=r'''#include <rex/thread.h>
#include <algorithm>
#include <atomic>
#include <chrono>
#include <condition_variable>
#include <deque>
#include <unordered_set>
#include <unordered_map>
#include <functional>
#include <memory>
#include <limits>
#include <thread>
#include <cstdio>
#include <cstdlib>
struct Thread{int handle=0;};using u64=uint64_t;
#define R_SUCCEEDED(x) ((x)==0)
#define R_FAILED(x) ((x)!=0)
constexpr int CUR_THREAD_HANDLE=0;
int svcGetThreadId(u64* p,int){*p=std::hash<std::thread::id>{}(std::this_thread::get_id());return 0;}
int waitSingleHandle(int,int){return 1;}
std::atomic<unsigned> wakes{0};std::atomic<bool> measure{false};
struct CountingCV {
 std::condition_variable cv;
 void notify_all(){cv.notify_all();}void notify_one(){cv.notify_one();}
 template<class L,class T>void wait_until(L& l,T t){auto result=cv.wait_until(l,t);if(measure&&result==std::cv_status::no_timeout)++wakes;}
};
namespace rex::thread {namespace {
using Clock=std::chrono::steady_clock;class NxThread{};
'''
helpers=r'''
State::~State()=default;
State& Current(){thread_local State s(Kind::Thread);if(!s.id)s.id=Identity();return s;}
void check(bool v){if(!v)std::abort();}
auto state(Kind kind){return std::make_shared<State>(kind);}
void signal(const std::shared_ptr<State>& s){std::lock_guard lock(Sync().mutex);check(Signal(*s,Current().id));}
auto wait(const std::shared_ptr<State>& s,int ms=2000,bool alertable=false){return Await({s},false,alertable,std::chrono::milliseconds(ms)).first;}
void queued(size_t n){const auto end=Clock::now()+std::chrono::seconds(3);for(;;){{std::lock_guard lock(Sync().mutex);if(Sync().waits.size()==n)return;}check(Clock::now()<end);std::this_thread::yield();}}
}} // namespace
int main(){using namespace rex::thread;
 unsigned cases=0;
 // Many unrelated sleepers and an audio-style semaphore: actual native wakes.
 std::vector<std::shared_ptr<State>> events;std::vector<std::thread> workers;
 for(int i=0;i<24;++i){auto s=state(Kind::Event);events.push_back(s);workers.emplace_back([s]{check(wait(s)==WaitResult::kSuccess);});}
 queued(24);auto sem=state(Kind::Semaphore);sem->maximum=1000;wakes=0;measure=true;
 for(int i=0;i<32;++i){signal(sem);std::this_thread::sleep_for(std::chrono::milliseconds(2));}
 measure=false;const auto unrelated=wakes.load();for(auto& s:events)signal(s);for(auto& t:workers)t.join();check(sem->count==32);cases+=32;
 // WaitAll never consumes the first object before the second is ready.
 auto a=state(Kind::Event),b=state(Kind::Event);a->signaled=true;
 check(Await({a,b},true,false,std::chrono::milliseconds(0)).first==WaitResult::kTimeout&&a->signaled);++cases;
 signal(b);check(Await({a,b},true,false,std::chrono::milliseconds(0)).first==WaitResult::kSuccess&&!a->signaled&&!b->signaled);++cases;
 check(Await({a,a},true,false,std::chrono::milliseconds(0)).first==WaitResult::kFailed);++cases;
 // Manual reset broadcasts only to its satisfied records; auto-reset to one.
 for(bool manual:{false,true}){
  auto e=state(Kind::Event);e->manual=manual;std::atomic<int> completed=0;
  std::thread x([&]{if(wait(e,100)==WaitResult::kSuccess)++completed;}),y([&]{if(wait(e,100)==WaitResult::kSuccess)++completed;});queued(2);signal(e);x.join();y.join();check(completed==(manual?2:1));++cases;
 }
 // Pulse satisfies existing records even though the event resets before wake.
 auto pulse=state(Kind::Event);std::thread px([&]{check(wait(pulse)==WaitResult::kSuccess);});queued(1);{std::lock_guard lock(Sync().mutex);pulse->signaled=true;Dispatch();pulse->signaled=false;}px.join();++cases;
 // APC is delivered only to an alertable caller, without consuming its object.
 auto apc_event=state(Kind::Event);std::atomic<State*> target=nullptr;std::atomic<int> called=0;
 std::thread apc([&]{target=&Current();check(wait(apc_event,2000,true)==WaitResult::kUserCallback);});queued(1);
 {std::lock_guard lock(Sync().mutex);target.load()->callbacks.push_back([&]{++called;});Dispatch();}apc.join();check(called==1&&!apc_event->signaled);++cases;
 // Atomic signal-and-wait ping-pong with no partial or lost consumption.
 auto req=state(Kind::Event),ack=state(Kind::Event);
 std::thread peer([&]{for(int i=0;i<200;++i){check(wait(req)==WaitResult::kSuccess);signal(ack);}});
 for(int i=0;i<200;++i){check(Await({ack},false,false,std::chrono::seconds(2),req).first==WaitResult::kSuccess);++cases;}peer.join();
 // A single batched Release satisfies three queued consumers and retains the fourth credit.
 NxSemaphore batch(0,8);auto shared=Of(&batch);std::atomic<int> admitted=0;std::vector<std::thread> consumers;
 for(int i=0;i<3;++i)consumers.emplace_back([&]{check(wait(shared)==WaitResult::kSuccess);++admitted;});queued(3);
 int previous=-1;check(batch.Release(4,&previous)&&previous==0);for(auto& t:consumers)t.join();check(admitted==3&&shared->count==1);
 check(!batch.Release(0,nullptr)&&!batch.Release(8,nullptr)&&shared->count==1);check(wait(shared,0)==WaitResult::kSuccess&&shared->count==0);cases+=4;
 // Recursive/abandoned mutant consumption preserves ownership and return code.
 auto mut=state(Kind::Mutant);mut->abandoned=true;
 check(wait(mut,0)==WaitResult::kAbandoned&&mut->owner==Current().id&&mut->recursion==1);check(wait(mut,0)==WaitResult::kSuccess&&mut->recursion==2);signal(mut);signal(mut);check(!mut->owner);cases+=3;
 printf("%u %u\n",cases,unrelated);
}
'''
def run(text,label):
 core=text[text.index('enum class Kind'):text.index('void Abandon(')]
 # Native object handles and Current are shells; dispatcher and Await are verbatim.
 core=core.replace('std::condition_variable','CountingCV')
 access=text[text.index('struct Access {'):text.index('template<class Base>')]
 objects=text[text.index('template<class Base>'):text.index('struct TimerControl {')]
 cpp=out/(label+'.cpp');cpp.write_text(prefix+core+access+objects+helpers)
 args=['C:/BuildTools/VC/Tools/Llvm/x64/bin/clang-cl.exe','/nologo','/std:c++20','/EHsc','/O2','/I'+str(root/'external/rexglue-win/win-amd64/include'),cpp.name,'/Fe:'+label+'.exe']
 cmd=out/(label+'.cmd');cmd.write_text('@echo off\ncd /d "%~dp0"\ncall "C:/BuildTools/VC/Auxiliary/Build/vcvars64.bat" >nul\n'+subprocess.list2cmdline(args)+'\n')
 p=subprocess.run(['cmd.exe','/d','/c',str(cmd)],capture_output=True,text=True);assert p.returncode==0,p.stdout+p.stderr
 p=subprocess.run([str(out/(label+'.exe'))],capture_output=True,text=True,timeout=30);assert p.returncode==0,(label,p.stdout,p.stderr)
 return tuple(map(int,p.stdout.split()))
old=(root/'build/startup-symbols-0.112/threading_switch.cpp').read_text();baseline=run(old,'baseline');candidate=run(source,'targeted');assert baseline[0]==candidate[0] and baseline[1]>=24 and candidate[1]<=2,(baseline,candidate)
r=dict(result='PASS',version='0.125.0',cases=candidate[0],unrelated_sleepers=24,semaphore_releases=32,baseline_unrelated_wakes=baseline[1],targeted_unrelated_wakes=candidate[1],production_dispatch_and_await_executed=True,wait_all_and_atomic_signal_wait=True,apc_pulse_manual_auto_timeout_and_abandonment=True,source_sha256=hashlib.sha256((root/'game/ports/switch/threading_switch.cpp').read_bytes()).hexdigest(),hardware_performance_verified=False)
(root/'reports/targeted-waits-host-0.125.json').write_text(json.dumps(r,indent=2));print(json.dumps(r,indent=2))
