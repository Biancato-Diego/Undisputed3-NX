#pragma once
#include <array>
#include <cstddef>
namespace ufc3::gpu {
// Cache only the address of an existing map node. The metadata is still read
// and initialized by InfoDe on every call; this never snapshots shader data.
// unordered_map keeps references stable across rehash. The owner never erases
// nodes while this cache lives; both containers die with the renderer.
template<class Key,class Value,size_t Count=4> struct RecentMetadata {
 struct Entry{const Key* key=nullptr;Value* value=nullptr;};
 std::array<Entry,Count> entries{};size_t next=0;
 template<class Map> Value& Get(const Key* key,Map& map){
  for(const auto& e:entries)if(e.key==key&&e.value)return *e.value;
  auto& value=map[key];entries[next]={key,&value};next=(next+1)%Count;return value;
 }
};
}
