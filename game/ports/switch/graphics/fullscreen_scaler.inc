#pragma once
#include <cstdint>
namespace ufc3::gpu::scaler {
// UFC3's D3D call packs width in the high half (see823898B8), unlike
// the old SDK comment. The presenter composes a full logical display with
// the native720p display directly; it never downsamples a finished frame.
inline constexpr uint32_t Size(uint32_t width,uint32_t height){return (width<<16)|height;}
inline bool ValidSize(uint32_t size){
 const uint32_t width=size>>16,height=size&65535u;
 return width&&height&&width<=8192&&height<=8192;
}
inline bool Supported(uint32_t source_xy,uint32_t source_wh,uint32_t output_xy,
                      uint32_t output_wh,uint32_t front_wh,uint32_t logical_wh){
 if(source_xy||output_xy||source_wh!=front_wh||!ValidSize(source_wh)||!ValidSize(output_wh))return false;
 // Equal rectangles retain the existing identity path. Resizing is allowed
 // only to the complete configured display or the physical720p display.
 return source_wh==output_wh||output_wh==logical_wh||output_wh==Size(1280,720);
}
inline bool ValidBuffer(uint32_t address,uint32_t words){
 return address&&!(address&3u)&&words&&words<=65536u&&uint64_t(address)+uint64_t(words)*4<=0x100000000ull;
}
}
