#pragma once
#include "manual_vfetch.inc"
#if defined(__aarch64__)
#include <arm_neon.h>
#endif
namespace ufc3::gpu::packed {
struct Source {
  const uint8_t* data=nullptr;
  uint32_t stride=0,endian=0,sign=0,integer=0,count=0;
  uint32_t Bytes() const {return count ? (count-1)*stride+4 : 0;}
  uint64_t Mode() const {
    return (uint64_t(1)<<62)|uint64_t(endian)|(uint64_t(sign)<<2)|
           (uint64_t(integer)<<3)|(uint64_t(stride)<<4)|(uint64_t(count)<<14);
  }
};
__attribute__((noinline)) inline void Scalar(const Source& s,uint8_t* destination) {
  for(uint32_t i=0;i<s.count;++i){
    float values[4];manual::Expand17(manual::ReadWord(s.data+uint64_t(i)*s.stride,s.endian),s.sign,s.integer,values);
    std::memcpy(destination+uint64_t(i)*16,values,16);
  }
}
__attribute__((noinline)) inline void Convert(const Source& s,uint8_t* destination) {
  uint32_t i=0;
#if defined(__aarch64__)
  const uint32x4_t mx=vdupq_n_u32(1023),my=vdupq_n_u32(2047);
  for(;s.count-i>=4;i+=4){
    uint32_t words[4];
    for(uint32_t j=0;j<4;++j)std::memcpy(words+j,s.data+uint64_t(i+j)*s.stride,4);
    uint8x16_t bytes=vreinterpretq_u8_u32(vld1q_u32(words));
    if(s.endian==1)bytes=vrev16q_u8(bytes);
    else if(s.endian==2)bytes=vrev32q_u8(bytes);
    else if(s.endian==3)bytes=vreinterpretq_u8_u16(vrev32q_u16(vreinterpretq_u16_u8(bytes)));
    const uint32x4_t w=vreinterpretq_u32_u8(bytes);
    uint32x4_t x=vandq_u32(w,mx),y=vandq_u32(vshrq_n_u32(w,10),my),z=vshrq_n_u32(w,21);
    float32x4_t fx,fy,fz;
    if(s.sign){
      fx=vcvtq_f32_s32(vsubq_s32(vreinterpretq_s32_u32(veorq_u32(x,vdupq_n_u32(512))),vdupq_n_s32(512)));
      fy=vcvtq_f32_s32(vsubq_s32(vreinterpretq_s32_u32(veorq_u32(y,vdupq_n_u32(1024))),vdupq_n_s32(1024)));
      fz=vcvtq_f32_s32(vsubq_s32(vreinterpretq_s32_u32(veorq_u32(z,vdupq_n_u32(1024))),vdupq_n_s32(1024)));
      if(!s.integer){
        fx=vmaxq_f32(vdivq_f32(fx,vdupq_n_f32(511)),vdupq_n_f32(-1));
        fy=vmaxq_f32(vdivq_f32(fy,vdupq_n_f32(1023)),vdupq_n_f32(-1));
        fz=vmaxq_f32(vdivq_f32(fz,vdupq_n_f32(1023)),vdupq_n_f32(-1));
      }
    }else{
      fx=vcvtq_f32_u32(x);fy=vcvtq_f32_u32(y);fz=vcvtq_f32_u32(z);
      if(!s.integer){fx=vdivq_f32(fx,vdupq_n_f32(1023));fy=vdivq_f32(fy,vdupq_n_f32(2047));fz=vdivq_f32(fz,vdupq_n_f32(2047));}
    }
    const float32x4x4_t values={{fx,fy,fz,vdupq_n_f32(1)}};
    vst4q_f32(reinterpret_cast<float*>(destination+uint64_t(i)*16),values);
  }
#endif
  if(i<s.count){Source tail=s;tail.data+=uint64_t(i)*s.stride;tail.count-=i;Scalar(tail,destination+uint64_t(i)*16);}
}
}
