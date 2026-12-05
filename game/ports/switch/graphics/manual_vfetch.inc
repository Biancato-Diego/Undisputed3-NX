#pragma once
// No SDK ABI changes: the encoded slots select original declaration entries.
#include <cstdint>
#include <cstddef>
#include <cstring>
namespace ufc3::gpu::manual {
inline uint32_t ReadWord(const uint8_t* p, uint32_t endian) {
  uint32_t word;
  std::memcpy(&word,p,sizeof(word)); // unaligned guest addresses are permitted
  if(endian==1)return ((word&0x00FF00FFu)<<8)|((word&0xFF00FF00u)>>8);
  if(endian==2)return ((word&0xFFu)<<24)|((word&0xFF00u)<<8)|((word>>8)&0xFF00u)|(word>>24);
  if(endian==3)return (word<<16)|(word>>16);
  return word;
}
inline void Expand17(uint32_t word, bool sign, bool integer, float* output) {
  constexpr uint32_t shifts[] = {0,10,21}, widths[] = {10,11,11};
  for (uint32_t i=0; i<3; ++i) {
    const uint32_t mask=(1u<<widths[i])-1, value=(word>>shifts[i])&mask;
    if (sign) {
      const int32_t number = int32_t(value ^ (1u<<(widths[i]-1))) - int32_t(1u<<(widths[i]-1));
      const float scaled = float(number) / float((1u<<(widths[i]-1))-1);
      output[i] = integer ? float(number) : scaled < -1.0f ? -1.0f : scaled;
    } else output[i] = integer ? float(value) : float(value)/float(mask);
  }
  output[3] = 1.0f;
}
struct Fetch {
  uint32_t slot{}, format{}, stride{}, sign{}, integer{}, original_swizzle{}, swizzle{};
  int32_t offset{};
};
inline uint32_t Mask(uint32_t swizzle) {
  uint32_t mask = 0;
  for (uint32_t i = 0; i < 4; ++i)
    if (((swizzle >> (i * 3)) & 7) != 7) mask |= 1u << i;
  return mask;
}
template<class Slots> bool Uses(uint32_t buffers, const Slots& slots, uint32_t ordinal) {
  if (ordinal >= 32) return false;
  for (uint32_t b = 0; b < 16; ++b)
    if (((buffers >> b) & 1) && slots[b] == 96 + ordinal) return true;
  return false;
}
template<class Words, class Patched, class Elements>
bool Resolve(const Words& original, const Patched& patched, const Elements& elements,
             uint32_t ordinal, Fetch& result) {
  if (ordinal >= 32 || ordinal >= elements.size() || original.size() != patched.size()) return false;
  const size_t source = size_t(elements[ordinal].instruccion) * 3;
  if (source + 2 >= original.size()) return false;
  const uint32_t reg = (original[source] >> 12) & 63;
  const uint32_t swizzle = original[source + 1] & 4095;
  size_t match = SIZE_MAX;
  // D3D patches fetch fields in place. Register/mask pairs are reused later
  // in skinning shaders: matching the first pair aliases distinct bone rows.
  const bool in_place = !(patched[source] & 31) && ((patched[source] >> 12) & 63) == reg &&
      Mask(patched[source + 1] & 4095) == Mask(swizzle);
  if (in_place) match = source;
  for (const auto& element : elements) {
    if (in_place) break;
    const size_t i = size_t(element.instruccion) * 3;
    if (i + 2 >= patched.size()) return false;
    if ((patched[i] & 31) || ((patched[i] >> 12) & 63) != reg) continue;
    if (match == SIZE_MAX) match = i;
    if (Mask(patched[i + 1] & 4095) == Mask(swizzle)) { match = i; break; }
  }
  if (match == SIZE_MAX) return false;
  const uint32_t d0 = patched[match], d1 = patched[match + 1], d2 = patched[match + 2];
  Fetch f{};
  f.slot = ((d0 >> 20) & 31) * 3 + ((d0 >> 25) & 3);
  f.format = (d1 >> 16) & 63;
  f.sign = (d1 >> 12) & 1; f.integer = (d1 >> 13) & 1;
  f.offset = (int32_t(d2 << 1) >> 9) * 4;
  f.stride = (d2 & 255) * 4;
  f.original_swizzle = swizzle; f.swizzle = d1 & 4095;
  if (f.slot > 95 || f.offset < 0) return false;
  switch (f.format) {
    case 6: case 7: case 16: case 17: case 25: case 26: case 31: case 32:
    case 33: case 34: case 35: case 36: case 37: case 38: case 57: break;
    default: return false;
  }
  result = f;
  return true;
}
}
