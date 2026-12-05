#pragma once
#include <cstdint>
namespace ufc3::gpu::profiling {
// Detailed GPU timestamp reports drain the fragment pipeline. Keep the two
// work boundary timestamps, but inspect interior stages on one work in120.
inline constexpr uint64_t kPeriod=120;
inline bool Detailed(uint64_t work){return work%kPeriod==0;}
inline bool Emit(uint64_t work,bool empty,bool end){return empty||end||Detailed(work);}
}
