#pragma once
#include <cstdint>
#include <cstring>
#include <algorithm>
#if defined(__aarch64__)
#include <arm_neon.h>
#endif
namespace ufc3::gpu::pm4 {
inline bool Range(uint32_t index,uint32_t count){return count>=8&&index>=0x4000&&uint64_t(index)+count<=0x48c0;}
inline void CopyBE(uint32_t* dst,const uint8_t* src,uint32_t count,uint64_t& generation){
 uint64_t changed=0;uint32_t i=0;
#if defined(__aarch64__)
 for(;i+4<=count;i+=4){
  const auto value=vreinterpretq_u32_u8(vrev32q_u8(vld1q_u8(src+uint64_t(i)*4)));
  const auto different=vshrq_n_u32(vmvnq_u32(vceqq_u32(vld1q_u32(dst+i),value)),31);
  changed+=vaddvq_u32(different);vst1q_u32(dst+i,value);
 }
#endif
 for(;i<count;++i){uint32_t v;std::memcpy(&v,src+uint64_t(i)*4,4);v=__builtin_bswap32(v);changed+=dst[i]!=v;dst[i]=v;}
 generation+=changed;
}
// Only the side-effect-free ALU/fetch banks qualify. Scratch, coherence,
// draw-trigger and window registers retain WriteRegister's original path.
template<class Cursor> [[gnu::noinline,gnu::noipa]] bool Write(Cursor& input,uint32_t* registers,
 uint64_t& vs,uint64_t& ps,uint64_t& fetch,uint32_t index,uint32_t count){
 if(!Range(index,count))return false;
 while(count){
  const uint32_t boundary=index<0x4400?0x4400:index<0x4800?0x4800:0x48c0;
  uint32_t n=std::min(count,boundary-index);
  if(input.mask)n=std::min(n,input.mask+1-input.pos);
  auto& gen=index<0x4400?vs:index<0x4800?ps:fetch;
  CopyBE(registers+index,input.base+uint64_t(input.pos)*4,n,gen);
  input.Skip(n);index+=n;count-=n;
 }
 return true;
}
}
