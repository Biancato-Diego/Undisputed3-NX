#pragma once
#include "shader_state.inc"
namespace ufc3::gpu::shader_reload {
inline bool Reuse(bool bound,std::span<const uint32_t> current,std::span<const uint32_t> previous){
 return bound && !current.empty() && shader_state::Equal(current,previous);
}
}
