// Used only by the graphics thread. Four single-frame captures after the first
// skin draw; never a continuous framebuffer dump or an unbounded allocation.
#pragma once
#include <chrono>
#include <atomic>
namespace ufc3::gpu::capture {
inline std::atomic<bool> manual_requested{false};
inline void RequestManual(){manual_requested.store(true,std::memory_order_release);}
inline bool armed = false;
inline bool enabled = false;
inline unsigned requested = 0;
inline std::chrono::steady_clock::time_point previous{};
inline int step_capture = -1;
inline unsigned small_steps = 0, large_steps = 0;
inline bool AllowStep(int capture, unsigned width, unsigned height) {
  if (step_capture != capture) {
    step_capture = capture;
    small_steps = large_steps = 0;
  }
  auto& count = width >= 256 || height >= 256 ? large_steps : small_steps;
  // Reserve one of the global64 readback slots for the final scene of each
  // of four captures: 7 small +7 large +1 final =60 slots at most.
  if (count >= 7) return false;
  ++count;
  return true;
}
inline void Arm() { if(enabled)armed = true; }
inline unsigned Poll() {
  const bool manual=manual_requested.exchange(false,std::memory_order_acquire);
  if(!enabled&&!manual)return 0;
  const auto now = std::chrono::steady_clock::now();
  if(manual){
    if(requested>=4)return 0;
    previous=now;return ++requested;
  }
  if(!enabled)return 0;
  if (!armed || requested >= 4 || (requested && now - previous < std::chrono::seconds(30))) return 0;
  previous = now;
  return ++requested;
}
}
