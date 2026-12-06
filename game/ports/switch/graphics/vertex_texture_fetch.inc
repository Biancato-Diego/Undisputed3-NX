#pragma once
#include <array>
#include <cstddef>
#include <cstdint>
#include <span>
namespace ufc3::gpu::vertex_texture {
// Read scheduled fetch instructions, not ALU words whose low bits look like
// texture opcodes. Two 48-bit control-flow instructions share each triplet.
inline uint32_t FetchMask(std::span<const uint32_t> code){
 if(code.size()%3)return 0;
 size_t limit=code.size()/3;uint32_t mask=0;
 for(size_t pair=0;pair<limit;++pair){
  const size_t at=pair*3;
  const uint64_t cf[2]={uint64_t(code[at])|(uint64_t(code[at+1]&65535)<<32),
                       uint64_t(code[at+1]>>16)|(uint64_t(code[at+2])<<16)};
  for(uint64_t word:cf){
   const unsigned op=unsigned(word>>44)&15;
   if(!((op>=1&&op<=6)||op==13||op==14))continue;
   const unsigned address=unsigned(word)&4095,count=unsigned(word>>12)&7,sequence=unsigned(word>>16)&4095;
   if(count&&address<limit)limit=address;
   if(uint64_t(address)+count>code.size()/3)continue;
   for(unsigned i=0;i<count;++i){
    if(!((sequence>>(i*2))&1))continue;
    const uint32_t fetch=code[(address+i)*3];
    if((fetch&31)==1)mask|=1u<<((fetch>>20)&31);
   }
  }
 }
 return mask;
}
inline std::array<uint8_t,32> Slots(std::span<const uint32_t> code){
 const uint32_t used=FetchMask(code);std::array<uint8_t,32> out{};
 for(unsigned binding=0;binding<32;++binding){
  out[binding]=uint8_t(binding);
  // Match XenosRecomp's sampler-table rule: direct binding first, then the
  // XDK vertex sN -> fetch16+N mapping. Fragment samplers never use this map.
  if(!(used&(1u<<binding))&&binding<16&&(used&(1u<<(binding+16))))out[binding]=uint8_t(binding+16);
 }
 return out;
}
}
