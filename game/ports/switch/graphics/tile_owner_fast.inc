#pragma once
#include <cstdint>
#include <algorithm>
#if defined(__aarch64__)
#include <arm_neon.h>
#endif
namespace ufc3::gpu::tiles {
inline uint64_t checks=0,fast_returns=0;
inline void Stamp(uint64_t* owners,uint64_t own,uint32_t base,uint64_t count){
 count=std::min<uint64_t>(count,2048);base&=2047;
 while(count){uint32_t n=uint32_t(std::min<uint64_t>(count,2048-base));std::fill_n(owners+base,n,own);count-=n;base=0;}
}
// TraerBaldosas has no effects when every covered tile is empty or already
// belongs to this target. Check that common case in contiguous vector blocks,
// preserving the original2048-tile wrapping, including oversized surfaces.
inline bool Foreign(const uint64_t* owners,uint64_t own,uint32_t base,uint64_t count){
 count=std::min<uint64_t>(count,2048);base&=2047;
 while(count){
  uint32_t n=uint32_t(std::min<uint64_t>(count,2048-base));
  const uint64_t* p=owners+base;uint32_t i=0;
#if defined(__aarch64__)
  const uint64x2_t zero=vdupq_n_u64(0),key=vdupq_n_u64(own);
  const auto valid=[&](uint64x2_t v){return vorrq_u64(vceqq_u64(v,zero),vceqq_u64(v,key));};
  for(;i+8<=n;i+=8){const uint64x2_t ok=vandq_u64(vandq_u64(valid(vld1q_u64(p+i)),valid(vld1q_u64(p+i+2))),vandq_u64(valid(vld1q_u64(p+i+4)),valid(vld1q_u64(p+i+6))));if(vgetq_lane_u64(ok,0)!=~uint64_t(0)||vgetq_lane_u64(ok,1)!=~uint64_t(0))return true;}
  for(;i+2<=n;i+=2){const uint64x2_t ok=valid(vld1q_u64(p+i));if(vgetq_lane_u64(ok,0)!=~uint64_t(0)||vgetq_lane_u64(ok,1)!=~uint64_t(0))return true;}
#endif
  for(;i<n;++i)if(p[i]&&p[i]!=own)return true;
  count-=n;base=0;
 }
 return false;
}
}
