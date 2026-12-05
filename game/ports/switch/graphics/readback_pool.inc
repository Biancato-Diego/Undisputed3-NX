#pragma once
#include <array>
#include <vector>
#include <cstdint>
#include <utility>
namespace ufc3::gpu::readback {
// Ownership moves out while a work uses an image, then returns to that work's
// slot. Take is only allowed after EmpezarTrabajo waited for the slot fence.
// Keep at most2MiB/24images per slot; oversized/changed scenes use normal frees.
template<class Image> struct Pool {
 static constexpr uint32_t kLimit=2*1024*1024,kCount=24;
 std::array<std::vector<Image>,3> slots;
 std::array<uint32_t,3> bytes{};
 uint64_t hits=0,kept=0;
 bool Take(unsigned slot,uint32_t width,uint32_t height,uint32_t format,bool safe,Image& out){
  if(!safe||slot>=3||out.viva)return false;
  auto& rows=slots[slot];
  for(size_t i=0;i<rows.size();++i){auto& row=rows[i];
   if(row.ancho!=width||row.alto!=height||uint32_t(row.formato)!=format)continue;
   bytes[slot]-=row.memoria.bytes;out=std::exchange(row,Image{});
   rows.erase(rows.begin()+i);++hits;return true;
  }
  return false;
 }
 bool Return(unsigned slot,Image& image){
  if(slot>=3||!image.viva||!image.memoria.bytes||image.memoria.bytes>kLimit||
     slots[slot].size()>=kCount||bytes[slot]>kLimit-image.memoria.bytes)return false;
  bytes[slot]+=image.memoria.bytes;slots[slot].push_back(std::exchange(image,Image{}));++kept;return true;
 }
};
}
