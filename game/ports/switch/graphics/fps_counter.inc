#pragma once
#include <cstdint>
#include <cmath>
namespace ufc3::gpu::fps {
// Uses completed producer frame intervals, not UI paints or simulation ticks.
// Record is called by the same ring thread that draws the counter.
class Counter {
 public:
  void Record(uint64_t now) {
    if (!started_ || now<last_ || now-last_>5000000000ull) {
      started_=true;begin_=last_=now;frames_=0;tenths_=-1;return;
    }
    ++frames_;last_=now;
    const uint64_t elapsed=now-begin_;
    if(elapsed>=1000000000ull){
      tenths_=int(std::lround(double(frames_)*10000000000.0/double(elapsed)));
      begin_=now;frames_=0;
    }
  }
  int Tenths()const{return tenths_;}
 private:
  bool started_=false;
  uint64_t begin_=0,last_=0,frames_=0;
  int tenths_=-1;
};
inline Counter counter;
}
