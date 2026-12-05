#pragma once
#include <algorithm>
#include <span>
#include <cstdint>
namespace ufc3::gpu::shader_state {
inline bool Equal(std::span<const uint32_t> a,std::span<const uint32_t> b){
 return a.size()==b.size() && std::equal(a.begin(),a.end(),b.begin());
}
}
