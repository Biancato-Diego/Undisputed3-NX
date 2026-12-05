"""Exercise the actual timer queue and NxTimer cancellation/lifetime code.

Windows host adapters provide only the wait-object shell and clock mapping.
Guest NT ABI, FILETIME conversion and APC delivery have a separate device test.
"""
from pathlib import Path
import hashlib,json,subprocess
import argparse
parser=argparse.ArgumentParser();parser.add_argument('--version',default='0.65');version=parser.parse_args().version
root=Path(__file__).resolve().parent
source=(root/'game/ports/switch/threading_switch.cpp').read_text(encoding='utf-8')
body=source[source.index('struct TimerControl {'):source.index('\nu64 AllowedCores()')]
queue=(root/'sdk-overlay-src/timer_queue_switch.cpp').read_text(encoding='utf-8')
queue_body=queue[queue.index('namespace dp = disruptorplus;'):]
out=root/'build/native-timer-host';out.mkdir(exist_ok=True)
prefix=r'''
#include <algorithm>
#include <atomic>
#include <chrono>
#include <condition_variable>
#include <forward_list>
#include <functional>
#include <iostream>
#include <memory>
#include <mutex>
#include <stdexcept>
#include <thread>
#include <vector>
#include <disruptorplus/multi_threaded_claim_strategy.hpp>
#include <disruptorplus/ring_buffer.hpp>
#include <disruptorplus/sequence_barrier.hpp>
#include <disruptorplus/spin_wait_strategy.hpp>
#include <rex/thread/timer_queue.h>
#include <rex/thread/atomic.h>
#define assert_not_null(x) do{if(!(x))std::abort();}while(0)
#define assert_true(x) do{if(!(x))std::abort();}while(0)
namespace rex::thread { void set_current_thread_name(const char*){} }
namespace rex::thread {
void MaybeYield(){std::this_thread::yield();}
bool atomic_cas(int32_t old_value,int32_t new_value,volatile int32_t* value){
 return std::atomic_ref<int32_t>(*const_cast<int32_t*>(value)).compare_exchange_strong(old_value,new_value);
}
void atomic_store_release(int32_t v,volatile int32_t* p){
 std::atomic_ref<int32_t>(*const_cast<int32_t*>(p)).store(v,std::memory_order_release);
}
}
namespace rex::chrono { using hundrednanoseconds=std::chrono::duration<int64_t,std::ratio<1,10000000>>; }
namespace std::chrono {
template<>struct clock_time_conversion<steady_clock,system_clock>{
 template<class D>steady_clock::time_point operator()(const time_point<system_clock,D>& t)const {
  return steady_clock::now()+duration_cast<steady_clock::duration>(t-system_clock::now());
 }
};
}
'''
shell=r'''
namespace rex::thread {
using WClock_=std::chrono::system_clock;using GClock_=std::chrono::steady_clock;
enum class Kind{Event};
struct State{explicit State(Kind){}bool manual=false,signaled=false;};
struct Hub{std::mutex mutex;std::condition_variable changed;};
Hub& Sync(){static Hub h;return h;}
void Dispatch(){Sync().changed.notify_all();}
class Timer{
public:
 virtual ~Timer()=default;virtual bool Cancel()=0;
 virtual bool SetOnceAfter(rex::chrono::hundrednanoseconds,std::function<void()>)=0;
 virtual bool SetOnceAt(WClock_::time_point,std::function<void()>)=0;
 virtual bool SetOnceAt(GClock_::time_point,std::function<void()>)=0;
 virtual bool SetRepeatingAfter(rex::chrono::hundrednanoseconds,std::chrono::milliseconds,std::function<void()>)=0;
 virtual bool SetRepeatingAt(WClock_::time_point,std::chrono::milliseconds,std::function<void()>)=0;
 virtual bool SetRepeatingAt(GClock_::time_point,std::chrono::milliseconds,std::function<void()>)=0;
};
template<class T>class Object:public T {
protected:std::shared_ptr<State> state_;
public:explicit Object(std::shared_ptr<State> s):state_(std::move(s)){}
 bool Wait(std::chrono::milliseconds timeout){
  std::unique_lock lock(Sync().mutex);
  if(!Sync().changed.wait_for(lock,timeout,[&]{return state_->signaled;}))return false;
  if(!state_->manual)state_->signaled=false;return true;
 }
};
'''
main=r'''
}
using namespace rex::thread;using namespace std::chrono_literals;
unsigned checks=0;
void check(bool good,const char* why){++checks;if(!good)throw std::runtime_error(why);}
void until(const std::function<bool()>& condition){
 auto end=std::chrono::steady_clock::now()+5s;
 while(!condition()){if(std::chrono::steady_clock::now()>end)throw std::runtime_error("callback wait deadline");std::this_thread::yield();}
}
int main(){
 {
  NxTimer manual(true),automatic(false);uint32_t state=99;
  check(!manual.Wait(0ms)&&!automatic.Wait(0ms),"initial state");
  check(manual.SetOnceAt(GClock_::now()+10ms,{}),"manual arm");
  check(manual.Wait(2s)&&manual.Wait(0ms),"manual persistent signal");
  check(manual.CancelAndReadState(&state)&&state==1&&manual.Wait(0ms),"manual cancel state remains signaled");
  check(manual.SetOnceAt(GClock_::now()+1h,{})&&!manual.Wait(0ms),"rearm clears signal");
  check(manual.CancelAndReadState(&state)&&state==0&&!manual.Wait(20ms),"cancel unsignaled");
  check(automatic.SetOnceAt(WClock_::now()+10ms,{}),"wall-clock deadline mapping");
  check(automatic.Wait(2s)&&!automatic.Wait(0ms),"auto reset consumes once");
  check(automatic.CancelAndReadState(&state)&&state==0,"auto current state after consumption");
  for(auto due:{WClock_::time_point::min(),WClock_::time_point(WClock_::duration(1)),WClock_::now()-48h,WClock_::now()}){
   check(automatic.SetOnceAt(due,{}),"expired wall deadline arm");
   check(automatic.Wait(2s)&&!automatic.Wait(0ms),"expired wall deadline must fire now");
  }
  check(automatic.SetOnceAt(WClock_::time_point::max(),{})&&!automatic.Wait(20ms),"far future must saturate rather than wrap into past");
  check(automatic.Cancel(),"cancel saturated deadline");
  check(automatic.SetRepeatingAt(GClock_::now()+5ms,10ms,{}),"periodic arm");
  for(unsigned i=0;i<4;++i)check(automatic.Wait(2s),"periodic recurrence");
  check(automatic.CancelAndReadState(&state)&&state<=1,"periodic cancel");
  if(state)check(automatic.Wait(0ms),"drain pending signal");
  check(!automatic.Wait(30ms),"no future recurrence after cancel");
 }
 {
  NxTimer timer(false);std::atomic<bool> entered=false,release=false,finished=false;
  auto owner=std::make_shared<int>(42);std::weak_ptr<int> weak=owner;
  timer.SetOnceAt(GClock_::now(),[owner,&entered,&release]{entered=true;while(!release.load())std::this_thread::yield();});owner.reset();
  until([&]{return entered.load();});
  std::jthread cancel([&]{timer.Cancel();finished=true;});
  std::this_thread::sleep_for(10ms);check(!finished.load(),"cancel must wait for active callback");
  release=true;cancel.join();check(finished&&weak.expired(),"callback creator released on cancellation");
 }
 {
  NxTimer timer(false);std::atomic<unsigned> called=0;
  auto owner=std::make_shared<int>(7);std::weak_ptr<int> weak=owner;
  timer.SetOnceAt(GClock_::now()+1h,[owner]{ });owner.reset();
  check(!weak.expired(),"armed callback retains creator");
  check(timer.SetOnceAt(GClock_::now()+5ms,[&]{++called;}),"rearm pending timer");
  check(weak.expired(),"old queued generation cannot retain creator after rearm");
  check(timer.Wait(2s),"replacement timer fires");timer.Cancel();
  check(called==1,"replacement callback identity");
 }
 {
  auto owner=std::make_shared<int>(9);std::weak_ptr<int> weak=owner;
  {NxTimer timer(false);timer.SetOnceAt(GClock_::now()+1h,[owner]{});owner.reset();}
  check(weak.expired(),"closing pending timer releases callback ownership");
 }
 {
  NxTimer timer(false);std::atomic<unsigned> n=0;
  timer.SetRepeatingAt(GClock_::now(),5ms,[&]{++n;timer.Cancel();});
  until([&]{return n.load()!=0;});std::this_thread::sleep_for(20ms);
  check(n==1,"callback self-cancel cannot repeat or deadlock");
 }
 for(unsigned i=0;i<200;++i){
  NxTimer timer(false);std::atomic<unsigned> n=0;std::atomic<bool> armed=false;
  std::jthread producer([&]{timer.SetOnceAt(GClock_::now()+1ms,[&]{++n;});armed=true;});
  until([&]{return armed.load();});if(i%2)std::this_thread::sleep_for(1ms);
  uint32_t state=99;check(timer.CancelAndReadState(&state)&&state<=1,"racing cancellation result");
  unsigned before=n;std::this_thread::sleep_for(2ms);check(n==before,"callback cannot execute after cancel returns");
 }
 ShutdownSwitchTimerQueue();
 // Native queue owners and guest PCR owners must exclude each other using
 // the same real word. Neither route is allowed to alter a target context.
 alignas(4) uint32_t owner=0;uint64_t counter=0;
 std::vector<std::jthread> contenders;
 for(unsigned thread=0;thread<4;++thread)contenders.emplace_back([&,thread]{
  for(unsigned i=0;i<10000;++i){
   if(thread%2)ufc3::nx::LockNativeApc(&owner);
   else while(!rex::thread::atomic_cas(0u,0x12340000u+thread,&owner))std::this_thread::yield();
   ++counter;
   if(thread%2)ufc3::nx::UnlockNativeApc(&owner);
   else rex::thread::atomic_store_release(0u,&owner);
  }
 });
 contenders.clear();check(counter==40000&&owner==0,"mixed native and guest APC lock ownership");
 std::cout<<"PASS "<<checks<<" checks; 200 dispatch/cancel races; real production timer queue and NxTimer bodies\n";
}
'''
apc_helper=(root/'game/ports/switch/native_apc_lock.inc').read_text(encoding='utf-8')
deadline_helper=(root/'game/ports/switch/timer_deadline.inc').read_text(encoding='utf-8')
cpp=out/'timers.cpp';cpp.write_text(prefix+apc_helper+deadline_helper+queue_body+shell+body+main,encoding='utf-8')
sdk=root/'external/rexglue-win/win-amd64/include'
dp=root/'external/rexglue-source/rexglue-sdk-0.10.0/thirdparty/disruptorplus/include'
cmd=out/'build.cmd';cmd.write_text('@echo off\ncd /d "%~dp0"\ncall "C:\\BuildTools\\VC\\Auxiliary\\Build\\vcvars64.bat" >nul\n"C:\\BuildTools\\VC\\Tools\\Llvm\\x64\\bin\\clang-cl.exe" /nologo /std:c++20 /EHsc /O2 /I"'+str(sdk)+'" /I"'+str(dp)+'" timers.cpp /Fe:timers.exe\n',encoding='utf-8')
result=subprocess.run(['cmd','/c',str(cmd)],capture_output=True,text=True)
if result.returncode:raise SystemExit(result.stdout+result.stderr)
result=subprocess.run([str(out/'timers.exe')],capture_output=True,text=True,timeout=45)
if result.returncode:raise SystemExit(result.stdout+result.stderr)
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
report={'version':version+'.0','result':'PASS','dispatch_cancel_races':200,
 'real_native_timer_and_sdk_queue_bodies_executed':True,'manual_auto_reset_cancel_snapshot_rearm_and_periodic_checked':True,
 'active_callback_quiescence_creator_release_pending_close_and_self_cancel_checked':True,
 'native_timer_fragment_sha256':hashlib.sha256(body.encode()).hexdigest(),
 'queue_fragment_sha256':hashlib.sha256(queue_body.encode()).hexdigest(),
 'threading_source_sha256':sha(root/'game/ports/switch/threading_switch.cpp'),
 'queue_source_sha256':sha(root/'sdk-overlay-src/timer_queue_switch.cpp'),
 'native_guest_apc_lock_operations_passed':40000,'native_apc_lock_helper_sha256':sha(root/'game/ports/switch/native_apc_lock.inc'),
 'past_and_extreme_future_deadlines_checked':True,'deadline_helper_sha256':sha(root/'game/ports/switch/timer_deadline.inc'),
 'harness_sha256':sha(Path(__file__)),'host_executable_sha256':sha(out/'timers.exe'),'output':result.stdout.strip(),
 'scope':'Actual NxTimer and SDK TimerQueue code on Windows host wait/clock shells; guest NT ABI, guest FILETIME scaling and APC dispatch require native Switch preflight.'}
(root/('reports/native-timer-host-verification-'+version+'.json')).write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8')
print(json.dumps(report,indent=2))
