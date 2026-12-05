#pragma once
#include <cstdint>
#include <cstddef>
struct Ufc3CpuSample {uint64_t tid,pc,lr,cpu_ticks;};
extern "C" size_t Ufc3SampleCpu(Ufc3CpuSample* output,size_t capacity);
extern "C" void Ufc3RequestFightSample();
