// Bounded native PC sampling, following the measurement approach inspected in
// gtav-nx (c880e6c4). No guest memory, stack contents or synchronization is changed.
#include "cpu_sampling_api.inc"
#include <cstdio>
#include <array>
#include <atomic>
#include <switch.h>
extern "C" void _start();
namespace ufc3::cpu_sampling {
// Profiling pauses native threads briefly. Keep it opt-in for normal play.
inline bool Enabled(){static const bool enabled=[] {
 if(FILE* f=std::fopen("sdmc:/switch/ufc3/cpu_profile.flag","rb")){std::fclose(f);return true;}
 REXLOG_INFO("[cpu-samples] disabled for normal play; cpu_profile.flag enables the bounded sampler on next launch");return false;
}();return enabled;}
inline ::Thread worker{};
inline std::atomic<unsigned> state{0};
inline std::array<Ufc3CpuSample,2048> samples{};
inline void Run(void*) {
 size_t count=0;const uint64_t begin=armGetSystemTick();
 for(unsigned tick=0;tick<1024&&count<samples.size();++tick){
  svcSleepThread(8000000);
  count+=Ufc3SampleCpu(samples.data()+count,std::min(size_t(2),samples.size()-count));
 }
 // Every inspected thread is already resumed before any file or log operation.
 const uint64_t module=reinterpret_cast<uintptr_t>(&_start);
 const char* path="sdmc:/switch/ufc3/cpu_fight_0136.txt";
 bool written=false;
 if(FILE* f=std::fopen(path,"wb")){
  std::setvbuf(f,nullptr,_IOFBF,65536);
  bool okay=std::fprintf(f,"UFC3 0.136 native CPU samples; module=%016llX; samples=%zu; wall_ticks=%llu; tick_hz=%llu\ntid pc_offset lr_offset cpu_ticks\n",(unsigned long long)module,count,(unsigned long long)(armGetSystemTick()-begin),(unsigned long long)armGetSystemTickFreq())>0;
  for(size_t i=0;i<count;++i){const auto&s=samples[i];
   const auto pc=s.pc>=module?s.pc-module:UINT64_MAX;
   const auto lr=s.lr>=module?s.lr-module:UINT64_MAX;
   okay=(std::fprintf(f,"%016llX %016llX %016llX %016llX\n",(unsigned long long)s.tid,(unsigned long long)pc,(unsigned long long)lr,(unsigned long long)s.cpu_ticks)>0)&&okay;
  }
  okay=(std::fflush(f)==0)&&okay;written=(std::fclose(f)==0)&&okay;
 }
 REXLOG_INFO("[cpu-samples] collected={} saved={}; bounded native PC sample finished; no stack or guest memory dump",count,written);
 state.store(2,std::memory_order_release);
}
}
extern "C" void Ufc3RequestFightSample(){
 using namespace ufc3::cpu_sampling;
 if(!Enabled())return;
 unsigned current=state.load(std::memory_order_acquire);
 if(current==2){
  if(R_SUCCEEDED(waitSingleHandle(worker.handle,0))){threadClose(&worker);state.store(3,std::memory_order_release);}
  return;
 }
 unsigned expected=0;
 if(!state.compare_exchange_strong(expected,1,std::memory_order_acq_rel))return;
 const Result created=threadCreate(&worker,Run,nullptr,nullptr,65536,0x3B,-2);
 if(R_FAILED(created)){state.store(3,std::memory_order_release);REXLOG_WARN("[cpu-samples] worker unavailable: {:08X}",created);return;}
 const Result started=threadStart(&worker);
 if(R_FAILED(started)){threadClose(&worker);state.store(3,std::memory_order_release);REXLOG_WARN("[cpu-samples] worker start failed: {:08X}",started);}
 else REXLOG_INFO("[cpu-samples] bounded measurement started; at most 2048 samples, 2 threads per 8ms tick, one window per launch");
}
