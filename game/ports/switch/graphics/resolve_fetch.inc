#pragma once
#include <cstdint>
namespace ufc3::gpu::resolve {
// ColorFormat storage aliases only. Block-compressed textures cannot be the
// destination of an RB resolve, even after the game reuses its physical address.
inline uint32_t Family(uint32_t f) {
  switch(f) {
    case 2:case 8:return 1;
    case 3:return 2;case 4:return 3;case 15:return 4;
    case 6:case 14:case 50:return 5;
    case 7:case 54:return 6;
    case 25:return 7;case 26:return 8;case 32:return 9;
    case 22:case 23:return 10;
    default:return 0;
  }
}
inline bool Compatible(uint32_t requested,uint32_t resolved) {
  return Family(requested) && Family(requested)==Family(resolved);
}
}
