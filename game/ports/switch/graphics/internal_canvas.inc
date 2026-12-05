#pragma once
#include <cstdint>
#include <cstring>
namespace ufc3::gpu::canvas {
inline uint32_t Read(const uint8_t* p){uint32_t v;std::memcpy(&v,p,4);return __builtin_bswap32(v);}
inline void Write(uint8_t* p,uint32_t v){v=__builtin_bswap32(v);std::memcpy(p,&v,4);}
// sub_8273AAA8 initializes the engine's 20-byte screen description. Its
// caller uses words 0/1 for device/backbuffer dimensions, not XGetVideoMode's.
[[gnu::noinline]] inline bool Query(uint8_t* data,bool low){
 if(!low||Read(data)!=1280||Read(data+4)!=720)return false;
 Write(data,960);Write(data+4,540);return true;
}
// sub_82748AE8 maps mode 64 to the engine's viewport dimensions and half height.
// Keep its mode ID and aspect ratio; reject every other layout/mode.
[[gnu::noinline]] inline bool Viewport(uint8_t* data,uint32_t mode,bool low){
 if(!low||mode!=64||Read(data+44)!=360||Read(data+48)!=1280||Read(data+52)!=720)return false;
 Write(data+44,270);Write(data+48,960);Write(data+52,540);return true;
}
}
