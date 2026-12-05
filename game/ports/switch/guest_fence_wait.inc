// The 0.110 CPU sample repeatedly stopped in this original D3D wait monitor.
// Yield only the known BlockOnFence caller while its exact unsigned predicate
// is still pending. Keep the original monitor, its timeout and all writebacks.
#include <atomic>
#include <switch.h>
REX_EXTERN(__imp__sub_82374768);
namespace ufc3::guest_fence {
inline std::atomic<uint64_t> pauses{0};
}
extern "C" __attribute__((noinline)) void Ufc3FencePause200us(){
    ufc3::guest_fence::pauses.fetch_add(1,std::memory_order_relaxed);
    svcSleepThread(200000);
}
extern "C" REX_FUNC(sub_82374768){
    const uint64_t caller=ctx.lr;
    const uint32_t monitor=ctx.r3.u32,target=ctx.r30.u32;
    __imp__sub_82374768(ctx,base);
    if(caller!=0x8236F3C0||ctx.r3.u32!=1)return;
    const uint32_t device=REX_LOAD_U32(monitor);
    const uint32_t completed_ptr=REX_LOAD_U32(device+11024);
    const uint32_t next=REX_LOAD_U32(device+11036);
    const uint32_t completed=REX_LOAD_U32(completed_ptr);
    if(uint32_t(next-target)<uint32_t(next-completed))Ufc3FencePause200us();
}
extern "C" void Ufc3ReportFenceWait(){
    const auto count=ufc3::guest_fence::pauses.exchange(0,std::memory_order_relaxed);
    REXLOG_INFO("[guest-fence] pending monitor pauses={} at 200us; original completion, progress and timeout retained",count);
}
