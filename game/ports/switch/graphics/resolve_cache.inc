#pragma once
#include <cstdint>
namespace ufc3::gpu::resolve {
// Physical addresses are29 bits; dimensions are14 bits. Three independent
// format-family bits prevent same-size R8/RGBA8 resolves from evicting each other.
inline uint64_t Key(uint32_t base,uint32_t width,uint32_t height,uint32_t kind,bool depth) {
  // Keep the low32 bits equal to base: alternate-size sampling uses that ABI.
  return uint64_t(base) | (uint64_t(width&0x3FFF)<<32) |
         (uint64_t(height&0x3FFF)<<46) | (uint64_t(depth)<<60) | (uint64_t(kind&7)<<61);
}
template<class Format> uint32_t Kind(Format f,Format rgba8,Format r8,Format rg16,Format rgba16,Format z24) {
  return f==rgba8?0:f==r8?1:f==rg16?2:f==rgba16?3:f==z24?4:7;
}
}
