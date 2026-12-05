#pragma once
#include <array>
#include <cstdint>
#include <cstring>
#include <vector>
namespace ufc3::gpu::packet_cache {
// Immutable uploads may be reused only inside the work that allocated them.
// Hash is just an index: every hit compares ALL bytes, including on collision.
class Cache {
 struct Entry{uint64_t hash=0,gpu=0;std::vector<uint8_t> bytes;};
 std::array<Entry,32> entries_{};
 uint64_t work_=~uint64_t(0);
 void Begin(uint64_t work){if(work_==work)return;work_=work;for(auto&e:entries_)e.gpu=0;}
public:
 uint64_t lookups=0,hits=0,saved_bytes=0;
 uint64_t Find(uint64_t work,uint64_t hash,const uint8_t* bytes,uint32_t size){
  Begin(work);++lookups;
  if(!size||size>256u*1024u)return 0;
  const auto&e=entries_[hash&31u];
  if(e.gpu&&e.hash==hash&&e.bytes.size()==size&&std::memcmp(e.bytes.data(),bytes,size)==0){++hits;saved_bytes+=size;return e.gpu;}
  return 0;
 }
 void Store(uint64_t work,uint64_t hash,const uint8_t* bytes,uint32_t size,uint64_t gpu){
  Begin(work);if(!gpu||!size||size>256u*1024u)return;
  auto&e=entries_[hash&31u];e.hash=hash;e.bytes.assign(bytes,bytes+size);e.gpu=gpu;
 }
};
}
