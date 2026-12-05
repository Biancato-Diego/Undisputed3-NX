#pragma once
#include <atomic>
#include <chrono>
#include <cstdint>
namespace ufc3::audio_delivery {
struct Snapshot{uint64_t callbacks,late,max_gap_ns,max_work_ns;};
struct Counters{
 std::atomic<uint64_t> previous{0},period{0},callbacks{0},late{0},gap{0},work{0};
 static void Max(std::atomic<uint64_t>& dst,uint64_t value){auto old=dst.load();while(value>old&&!dst.compare_exchange_weak(old,value)){};}
 void Reset(){previous=period=callbacks=late=gap=work=0;}
 void Begin(uint64_t now,uint64_t bytes){
  const auto before=previous.exchange(now),expected=period.exchange(bytes*1000000000ull/(48000*8));
  ++callbacks;
  if(before&&now>=before){const auto delta=now-before;Max(gap,delta);if(expected&&delta>expected+expected/2)++late;}
 }
 void Finish(uint64_t begin,uint64_t end){if(end>=begin)Max(work,end-begin);}
 Snapshot Take(){return {callbacks.exchange(0),late.exchange(0),gap.exchange(0),work.exchange(0)};}
};
inline Counters counters;
inline std::atomic<const void*> owner{nullptr};
inline void Start(const void* p){const void* empty=nullptr;if(owner.compare_exchange_strong(empty,p))counters.Reset();}
inline void Stop(const void* p){const void* current=p;owner.compare_exchange_strong(current,nullptr);}
inline uint64_t Now(){return uint64_t(std::chrono::duration_cast<std::chrono::nanoseconds>(std::chrono::steady_clock::now().time_since_epoch()).count());}
struct Scope{
 bool observed;uint64_t start;
 Scope(const void* p,uint64_t bytes):observed(owner.load()==p),start(observed?Now():0){if(observed)counters.Begin(start,bytes);}
 ~Scope(){if(observed)counters.Finish(start,Now());}
};
}
