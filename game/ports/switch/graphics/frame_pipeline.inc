#pragma once
#include <cstdint>
namespace ufc3::gpu {
// Submit complete, fenced works, never an unfinished command list. The existing
// work rotation waits before recycling its uploads/descriptors and restores state.
struct FramePipeline {
  uint64_t frame=~uint64_t(0),work=~uint64_t(0),submitted=0;
  uint32_t draws=0,splits=0;
  static constexpr uint32_t kDrawBudget=256,kMaxSplits=4;
  [[gnu::noinline]] bool AfterDraw(uint64_t current_frame,uint64_t current_work,bool allowed){
    if(frame!=current_frame){frame=current_frame;splits=0;draws=0;work=current_work;}
    if(work!=current_work){work=current_work;draws=0;}
    if(!allowed||splits>=kMaxSplits)return false;
    if(++draws<kDrawBudget)return false;
    draws=0;++splits;++submitted;return true;
  }
};
}
