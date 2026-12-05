#pragma once
#include <cstdint>
#include "overlay_state.inc"
namespace ufc3::gpu::performance {
// Instanced audience: diffuse/specular with and without the additive lightmap.
// PS349/264 expose the same constants/samplers as PS182/428 except sampLigMapAdd.
// No fighter skin shader, particle shader or bootstrap/UI shader is selected.
inline bool SkipAudience(uint32_t vs,uint32_t ps){return !overlay::crowd.load(std::memory_order_relaxed) && vs==201 && (ps==182 || ps==428 || ps==349 || ps==264);}
}
