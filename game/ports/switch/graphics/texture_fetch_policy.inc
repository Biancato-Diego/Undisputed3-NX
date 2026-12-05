#pragma once
#include <cstdint>
namespace ufc3::gpu::texture {
// UFC3MONS app/common/main.cpp ApplyRebornOptions enables
// gpu_allow_invalid_fetch_constants. Match its type-0/type-2 policy in deko3d.
// Vertex and invalid-vertex fetches (types 3 and 1) remain rejected.
inline bool ReadableFetch(uint32_t word0) { return (word0 & 1u) == 0; }
}
