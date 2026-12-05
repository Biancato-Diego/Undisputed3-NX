#pragma once
#include <cstdint>
namespace ufc3::gpu::pacing {
inline uint32_t SelectHz(uint32_t requested){
  switch(requested){case 25:case 30:case 50:case 60:return requested;default:return 60;}
}
class Limiter60 {
 public:
  static constexpr uint64_t kPeriodNs=16666667; // ceil(1e9/60), never a 30Hz interval
  // A late frame rebases the deadline. Never try to repay missed frames in a burst.
  // Returning a delay does not advance the deadline; callers recheck after sleep.
  [[gnu::noinline]] uint64_t Step(uint64_t now,uint32_t requested=60){
    const uint32_t hz=SelectHz(requested);
    const uint64_t period=(1000000000ull+hz-1)/hz;
    if(!started_ || now<last_){started_=true;rate_=hz;last_=now;next_=now+period;return 0;}
    if(rate_!=hz){rate_=hz;next_=last_+period;}
    if(now<next_)return next_-now;
    last_=now;next_=now+period;return 0;
  }
 private:
  uint64_t last_=0,next_=0;uint32_t rate_=0;bool started_=false;
};
}
