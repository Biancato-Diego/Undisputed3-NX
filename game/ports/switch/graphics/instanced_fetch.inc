#pragma once
#include <cstdint>
#include <cstring>
#include <vector>
#if defined(__aarch64__)
#include <arm_neon.h>
#endif
// Included after manual_vfetch.inc in the native renderer and host harness.
namespace ufc3::gpu::instance {
inline bool Enabled(uint32_t shader) {return shader==201 || shader==508 || shader==528;}
inline unsigned Count(uint32_t shader) {return shader==528?2u:18u;}
struct Stream {uint32_t base,size,endian;};
inline void CopyStream(uint8_t* destination,const uint8_t* source,uint32_t bytes,uint32_t endian) {
 if(endian==0){if(bytes)std::memcpy(destination,source,bytes);return;}
 uint32_t offset=0;
#if defined(__aarch64__)
 // Four independent Xenos words per vector; preserve word and record order.
 for(;bytes-offset>=16;offset+=16) {
  uint8x16_t v=vld1q_u8(source+offset);
  if(endian==1)v=vrev16q_u8(v);
  else if(endian==2)v=vrev32q_u8(v);
  else v=vreinterpretq_u8_u16(vrev32q_u16(vreinterpretq_u16_u8(v)));
  vst1q_u8(destination+offset,v);
 }
#endif
 for(;offset<bytes;offset+=4){auto word=manual::ReadWord(source+offset,endian);std::memcpy(destination+offset,&word,4);}
}
// One storage binding carries distinct guest streams once each, plus bounds.
// D3D may patch the same fetch into many bone-matrix/position declarations.
struct Packet {
 std::vector<uint8_t> bytes;
 std::vector<Stream> streams;
 template<class Read> int Add(Stream s,Read read) {
  for(unsigned i=0;i<streams.size();++i)if(streams[i].base==s.base&&streams[i].size==s.size&&streams[i].endian==s.endian)return int(i);
  if(streams.size()>=32 || (s.size&3) || uint64_t(s.base)+s.size>0x20000000 || uint64_t(bytes.empty()?256:bytes.size())+s.size+255>(4u<<20))return -1;
  if(bytes.empty())bytes.resize(256,0);
  unsigned index=unsigned(streams.size()),start=unsigned(bytes.size());
  streams.push_back(s);bytes.resize((size_t(start)+s.size+255)&~size_t(255),0);
  std::memcpy(bytes.data()+index*8,&start,4);std::memcpy(bytes.data()+index*8+4,&s.size,4);
  const uint8_t* source=s.size?read(s.base):nullptr;
  CopyStream(bytes.data()+start,source,s.size,s.endian);
  return int(index);
 }
};
}
