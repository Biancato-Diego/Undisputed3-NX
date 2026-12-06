// Used only by the graphics thread. Four single-frame captures after the first
// skin draw; never a continuous framebuffer dump or an unbounded allocation.
#pragma once
#include <chrono>
#include <atomic>
#include <string>
#include <limits>
namespace ufc3::gpu::capture {
inline std::atomic<bool> manual_requested{false};
inline void RequestManual(){manual_requested.store(true,std::memory_order_release);}
inline std::atomic<unsigned> saved_capture{0},failed_capture{0},started_capture{0};
inline std::atomic<bool> in_progress{false};
inline std::atomic<int64_t> notice_until{0};
inline int64_t Milliseconds(){return std::chrono::duration_cast<std::chrono::milliseconds>(std::chrono::steady_clock::now().time_since_epoch()).count();}
inline void Saved(unsigned n){saved_capture=n;in_progress=false;notice_until=Milliseconds()+6000;}
inline void Failed(unsigned n){failed_capture=n;in_progress=false;notice_until=Milliseconds()+10000;}
inline bool Notice(){return manual_requested.load()||in_progress.load()||Milliseconds()<notice_until.load();}
inline const std::string& SessionFolder(){
 static const std::string folder="capturas-0.141/sessao-"+std::to_string(std::chrono::duration_cast<std::chrono::milliseconds>(std::chrono::system_clock::now().time_since_epoch()).count())+"-"+std::to_string(Milliseconds());
 return folder;
}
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
inline unsigned Poll(bool ready=true) {
  if(!ready)return 0; // preserve a manual request until prior readbacks drained
  const bool manual=manual_requested.exchange(false,std::memory_order_acquire);
  if(!enabled&&!manual)return 0;
  const auto now = std::chrono::steady_clock::now();
  if(manual){
    if(requested>=unsigned(std::numeric_limits<int>::max())){Failed(requested);return 0;}
    previous=now;started_capture=++requested;in_progress=true;notice_until=Milliseconds()+6000;return requested;
  }
  if(!enabled)return 0;
  if (!armed || requested >= 4 || (requested && now - previous < std::chrono::seconds(30))) return 0;
  previous = now;
  return ++requested;
}
}
