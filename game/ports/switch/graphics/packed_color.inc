// Xenos low-to-high RGBA layouts. Host RGBA8 is used because deko3d's
// packed RGB5/RGBA4 formats cannot be used as color render targets.
#include <cstdint>
#include <cstddef>
namespace ufc3::gpu::packed {
inline bool Format(uint32_t f) { return f==3 || f==4 || f==15; }
inline uint16_t Pack(uint32_t format,const uint8_t* rgba) {
  uint32_t word=0,shift=0;
  for (unsigned c=0;c<4;++c) {
    const unsigned width=format==15?4:format==3?(c==3?1:5):c==3?0:c==1?6:5;
    if (!width) continue;
    const uint32_t mask=(1u<<width)-1;
    word|=((uint32_t(rgba[c])*mask+127)/255)<<shift;shift+=width;
  }
  return uint16_t(word);
}
inline void Expand(uint32_t format,const uint8_t* source,size_t count,uint8_t* target) {
  for(size_t i=0;i<count;++i) {
    const uint32_t word=uint32_t(source[i*2])|uint32_t(source[i*2+1])<<8;
    unsigned shift=0;
    for(unsigned c=0;c<4;++c) {
      const unsigned width=format==15?4:format==3?(c==3?1:5):c==3?0:c==1?6:5;
      if(!width){target[i*4+c]=255;continue;}
      const uint32_t mask=(1u<<width)-1;
      target[i*4+c]=uint8_t((((word>>shift)&mask)*255+mask/2)/mask);shift+=width;
    }
  }
}
}
