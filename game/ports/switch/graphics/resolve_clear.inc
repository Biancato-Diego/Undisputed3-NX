#pragma once
#include <algorithm>
#include <cstdint>
namespace ufc3::gpu::clear {
struct Rect {
  uint32_t x,y,width,height;
  bool Empty() const { return !width || !height; }
  bool Covers(uint32_t w,uint32_t h) const { return x==0 && y==0 && width>=w && height>=h; }
};
inline Rect Region(int32_t x0,int32_t y0,int32_t x1,int32_t y1,uint32_t scale,uint32_t width,uint32_t height) {
  const auto clip=[&](int32_t value,uint32_t limit) {
    return uint32_t(std::clamp<int64_t>(int64_t(value)*scale,0,limit));
  };
  uint32_t left=clip(x0,width),top=clip(y0,height),right=clip(x1,width),bottom=clip(y1,height);
  return {left,top,right>left?right-left:0,bottom>top?bottom-top:0};
}
}
