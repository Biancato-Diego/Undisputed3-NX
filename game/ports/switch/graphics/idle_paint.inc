#pragma once
#include <atomic>
#include <cstdint>
namespace ufc3::gpu {
class IdlePaintGate {
 public:
  bool Allow(bool fresh,uint64_t now){
    if(!started_||now<last_||fresh||now>=next_){
      started_=true;last_=now;next_=now+1000000000ull;
      (fresh?fresh_:idle_).fetch_add(1,std::memory_order_relaxed);return true;
    }
    last_=now;skipped_.fetch_add(1,std::memory_order_relaxed);return false;
  }
  struct Stats{uint64_t fresh,idle,skipped;};
  Stats TakeStats(){return {fresh_.exchange(0),idle_.exchange(0),skipped_.exchange(0)};}
 private:
  bool started_=false;uint64_t last_=0,next_=0;
  std::atomic<uint64_t> fresh_{0},idle_{0},skipped_{0};
};
}
