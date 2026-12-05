#pragma once
#include <cstdint>
namespace ufc3::nx::scheduler {
// Horizon's preemptive worker level. Guest priorities remain in SDK/KTHREAD
// state; mapping them to arbitrary native priorities starves lower-priority
// services when six emulated CPUs share fewer physical cores.
inline constexpr int kWorkerPriority = 0x3B;
inline constexpr int WorkerPriority(uint64_t allowed) {
  return allowed & (uint64_t(1) << kWorkerPriority) ? kWorkerPriority : -1;
}
inline constexpr int AudioServicePriority(uint64_t allowed,bool decoder) {
  // PPC callbacks keep the shared guest priority to avoid starving guest
  // lock owners. Only the native decoder gets deadline priority.
  const int wanted=decoder?0x2F:kWorkerPriority;
  return allowed & (uint64_t(1)<<wanted) ? wanted : WorkerPriority(allowed);
}
inline constexpr uint64_t GuestCore(uint64_t allowed, uint32_t guest_cpu) {
  if (!allowed || guest_cpu >= 6) return 0;
  uint32_t count = 0;
  for (auto mask = allowed; mask; mask &= mask - 1) ++count;
  uint32_t ordinal = count >= 6 ? guest_cpu : (guest_cpu / 2) % count;
  for (uint32_t bit = 0; bit < 64; ++bit) {
    if (!(allowed & (uint64_t(1) << bit))) continue;
    if (!ordinal--) return uint64_t(1) << bit;
  }
  return 0;
}
}
