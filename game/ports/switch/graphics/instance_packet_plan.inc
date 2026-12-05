#pragma once
#include <array>
// Included after instanced_fetch.inc. Stream IDs and the exact existing SSBO
// layout stay unchanged; reserve the final packet once instead of growing and
// copying it every time a new stream is encountered.
namespace ufc3::gpu::instance {
struct PlannedPacket {
 std::vector<uint8_t> bytes;
 std::array<Stream,32> streams{};
 std::array<uint32_t,32> offsets{};
 uint32_t count=0,total=256;
 int Plan(Stream s){
  for(uint32_t i=0;i<count;++i)if(streams[i].base==s.base&&streams[i].size==s.size&&streams[i].endian==s.endian)return int(i);
  if(count>=32||(s.size&3)||uint64_t(s.base)+s.size>0x20000000||uint64_t(total)+s.size+255>(4u<<20))return -1;
  const uint32_t index=count++;streams[index]=s;offsets[index]=total;
  total=(total+s.size+255)&~255u;return int(index);
 }
 template<class Read>void Build(Read read){
  if(!count)return;
  bytes.resize(total,0);
  for(uint32_t i=0;i<count;++i){const auto&s=streams[i];
   std::memcpy(bytes.data()+i*8,&offsets[i],4);std::memcpy(bytes.data()+i*8+4,&s.size,4);
   CopyStream(bytes.data()+offsets[i],s.size?read(s.base):nullptr,s.size,s.endian);
  }
 }
};
inline uint64_t packets_built=0,packet_streams=0,packet_bytes=0;
}
