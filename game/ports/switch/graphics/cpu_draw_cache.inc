#pragma once
#include <array>
#include <cstdint>
#include <cstring>
#include <algorithm>
#if defined(__aarch64__)
#include <arm_neon.h>
#endif
namespace ufc3::gpu::cpu_draw {
// Renderer-thread owned. Callers validate work, generation, expiry and fetches.
template<class Row,unsigned Count=8> struct Recent {
 std::array<Row,Count> rows{};unsigned used=0,next=0;uint64_t hits=0;
 void Clear(){used=next=0;}
 template<class Predicate> const Row* Find(Predicate matches){
  for(unsigned age=0;age<used;++age){const unsigned i=(next+Count-1-age)%Count;
   if(matches(rows[i])){++hits;return &rows[i];}}
  return nullptr;
 }
 Row& Insert(){auto& row=rows[next];next=(next+1)%Count;used=std::min(used+1,Count);return row;}
};
// Every six-bit exponent yields a finite normal binary32 power of two.
inline uint32_t ColorScaleBits(uint32_t color_info){
 const uint32_t raw=(color_info>>20)&63u;
 const int exponent=raw<32?int(raw):int(raw)-64;
 return uint32_t(127+exponent)<<23;
}
// Bridge <=2 unchanged 16B registers, without crossing the dirty range.
// Re-emitted values always come from current registers, never stale shadows.
template<class Emit> uint32_t PushRuns(const uint32_t* current,uint32_t* shadow,
 uint32_t begin,uint32_t end,Emit emit){
 auto same=[&](uint32_t r){return std::memcmp(current+r*4,shadow+r*4,16)==0;};
 uint32_t pushed=0,at=begin/16,finish=end/16;
 while(at<finish){
#if defined(__aarch64__)
  while(at+4<=finish){
   const auto* a=reinterpret_cast<const uint8_t*>(current+at*4);
   const auto* b=reinterpret_cast<const uint8_t*>(shadow+at*4);
   const auto d=vorrq_u8(vorrq_u8(veorq_u8(vld1q_u8(a),vld1q_u8(b)),veorq_u8(vld1q_u8(a+16),vld1q_u8(b+16))),
                         vorrq_u8(veorq_u8(vld1q_u8(a+32),vld1q_u8(b+32)),veorq_u8(vld1q_u8(a+48),vld1q_u8(b+48))));
   if(vmaxvq_u8(d))break;at+=4;
  }
#endif
  while(at<finish&&same(at))++at;
  if(at==finish)break;
  uint32_t last=at+1,scan=last;
  while(scan<finish){
   if(!same(scan)){last=++scan;continue;}
   uint32_t next=scan+1;
   while(next<finish&&next-scan<=2&&same(next))++next;
   if(next<finish&&next-scan<=2){last=next+1;scan=last;}
   else break;
  }
  const uint32_t bytes=(last-at)*16;
  emit(at*16,bytes,current+at*4);
  std::memcpy(shadow+at*4,current+at*4,bytes);
  pushed+=last-at;at=last;
 }
 return pushed;
}
}
