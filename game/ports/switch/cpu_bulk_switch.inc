// Non-wrapping XDK memory operations use the ARM64 C runtime.
// Copies below64 bytes and overlaps retain the immutable original routine.
#include <atomic>
#include <algorithm>
#include <cstring>
#include <switch.h>
REX_EXTERN(__imp__sub_82EFCAC0);
REX_EXTERN(__imp__sub_82EFCA20);
namespace ufc3::cpu_bulk {
struct alignas(64) Counter {std::atomic<uint64_t> calls{0},bytes{0},samples{0},ticks{0};};
inline Counter counters[2];
struct Caller {std::atomic<uint32_t> address{0};std::atomic<uint64_t> samples{0},bytes{0},ticks{0};};
inline Caller callers[64];
inline bool Range(uint32_t address,uint32_t n){
 const uint64_t end=uint64_t(address)+n;
 // Keep MMIO and physical alias windows on the original path. Disjoint guest
 // pointers in A/C/E windows may still refer to overlapping physical pages.
 return end<=0x7F000000ull||(address>=0x82000000u&&end<=0xA0000000ull);
}
inline bool Disjoint(uint32_t d,uint32_t s,uint32_t n){return uint64_t(d)+n<=s||uint64_t(s)+n<=d;}
inline void Sample(uint32_t caller,uint32_t n,uint64_t ticks){
 if(!caller)return;
 for(unsigned step=0;step<4;++step){
  auto& c=callers[((caller>>2)+step)&63];uint32_t empty=0;
  if(c.address.load(std::memory_order_relaxed)!=caller&&!c.address.compare_exchange_strong(empty,caller,std::memory_order_relaxed))continue;
  c.samples.fetch_add(1,std::memory_order_relaxed);c.bytes.fetch_add(n,std::memory_order_relaxed);c.ticks.fetch_add(ticks,std::memory_order_relaxed);break;
 }
}
}
extern "C" REX_FUNC(sub_82EFCAC0){
 const uint32_t d=ctx.r3.u32,s=ctx.r4.u32,n=ctx.r5.u32;
 if(n<64||!ufc3::cpu_bulk::Range(d,n)||!ufc3::cpu_bulk::Range(s,n)||!ufc3::cpu_bulk::Disjoint(d,s,n)){
  __imp__sub_82EFCAC0(ctx,base);return;
 }
 // The original memcpy preserves its return value in the caller's red zone.
 REX_STORE_U64(ctx.r1.u32-8,ctx.r3.u64);
 // Shader/device update streams contain short disjoint blocks. Keep their
 // native path free of global counter atomics and timer sampling.
 if(n<256){std::memcpy(base+d,base+s,n);return;}
 auto& count=ufc3::cpu_bulk::counters[0];const bool sample=(count.calls.fetch_add(1,std::memory_order_relaxed)&127)==0;
 count.bytes.fetch_add(n,std::memory_order_relaxed);const uint32_t caller=uint32_t(ctx.lr);
 const uint64_t start=sample?armGetSystemTick():0;
 std::memcpy(base+d,base+s,n);
 if(sample){const uint64_t ticks=armGetSystemTick()-start;count.samples.fetch_add(1,std::memory_order_relaxed);count.ticks.fetch_add(ticks,std::memory_order_relaxed);ufc3::cpu_bulk::Sample(caller,n,ticks);}
}
extern "C" REX_FUNC(sub_82EFCA20){
 const uint32_t d=ctx.r3.u32,n=ctx.r5.u32;
 if(n<256||!ufc3::cpu_bulk::Range(d,n)){__imp__sub_82EFCA20(ctx,base);return;}
 auto& count=ufc3::cpu_bulk::counters[1];const bool sample=(count.calls.fetch_add(1,std::memory_order_relaxed)&127)==0;
 count.bytes.fetch_add(n,std::memory_order_relaxed);const uint32_t caller=uint32_t(ctx.lr);
 const uint64_t start=sample?armGetSystemTick():0;
 std::memset(base+d,ctx.r4.u8,n);
 if(sample){const uint64_t ticks=armGetSystemTick()-start;count.samples.fetch_add(1,std::memory_order_relaxed);count.ticks.fetch_add(ticks,std::memory_order_relaxed);ufc3::cpu_bulk::Sample(caller,n,ticks);}
}
extern "C" void Ufc3ReportCpuBulk(){
 using namespace ufc3::cpu_bulk;
 for(unsigned i=0;i<2;++i){auto& c=counters[i];REXLOG_INFO("[cpu-native] {} interval calls={} bytes={} sampled-calls={} sampled-ticks={}",i?"memset":"memcpy",c.calls.exchange(0),c.bytes.exchange(0),c.samples.exchange(0),c.ticks.exchange(0));}
 struct Row{uint32_t address;uint64_t samples,bytes,ticks;};Row rows[64];unsigned size=0;
 for(auto& c:callers){const auto a=c.address.load();const auto n=c.samples.exchange(0),b=c.bytes.exchange(0),t=c.ticks.exchange(0);if(a&&n)rows[size++]={a,n,b,t};}
 std::sort(rows,rows+size,[](const Row&a,const Row&b){return a.ticks>b.ticks;});
 for(unsigned i=0;i<std::min(size,4u);++i)REXLOG_INFO("[cpu-native-caller] return-PC={:08X} samples={} bytes={} native-ticks={}; sampled 1/128 large calls",rows[i].address,rows[i].samples,rows[i].bytes,rows[i].ticks);
}
