#pragma once
#include <cstdint>
#include <cstring>
namespace ufc3::gpu::texture_quality {
// Quality0 is original. Quality1/2 clamp the minimum mip to1/2, using only
// mip levels actually supplied by the game. Never mutate a guest descriptor.
inline bool Select(const uint32_t* original,uint32_t quality,uint32_t* result){
 if((original[0]&1u)||!quality||quality>2)return false;
 const uint32_t format=original[1]&63;
 if(format!=18&&format!=19&&format!=20)return false; // BC1/2/3 color only
 if(((original[5]>>9)&3)!=1||!((original[5]>>12)&0x1FFFFu))return false;
 const uint32_t width=(original[2]&8191)+1,height=((original[2]>>13)&8191)+1;
 if(width<128||height<128)return false;
 if(((original[3]>>23)&3)==2)return false; // guest explicitly requests base-only
 const uint32_t lo=(original[4]>>2)&15,hi=(original[4]>>6)&15;
 if(hi<=lo)return false;
 const uint32_t wanted=quality>hi?hi:quality;
 if(wanted<=lo)return false;
 std::memcpy(result,original,6*sizeof(uint32_t));
 result[4]=(result[4]&~(15u<<2))|(wanted<<2);
 return true;
}
}
