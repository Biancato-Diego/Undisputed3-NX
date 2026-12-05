#pragma once
#include "npc_inputs.inc"
#include <array>
#include <cstdio>
#include <cstring>
namespace ufc3::gpu::npc_auto {
inline const char* flag_path="sdmc:/switch/ufc3/npc_profile.flag";
// Read only when PS238 first appears; the enable file is consumed once.
inline bool Enabled(){
 static const bool enabled=[] {
  FILE* f=std::fopen(flag_path,"rb");if(!f)return false;
  std::fclose(f);std::remove(flag_path);return true;
 }();return enabled;
}
struct Gate {
 struct Key {uint32_t vs=0;std::array<uint32_t,12> fetch{};};
 std::array<Key,4> rows{};unsigned used=0;
 unsigned Admit(unsigned ps,unsigned vs,const uint32_t* fetch){
  if(ps!=238||used==rows.size()||!fetch||!npc_capture::LinearBc3Bytes(fetch))return 0;
  for(unsigned i=0;i<used;++i)if(rows[i].vs==vs&&std::memcmp(rows[i].fetch.data(),fetch,48)==0)return 0;
  auto& key=rows[used];key.vs=vs;std::memcpy(key.fetch.data(),fetch,48);
  // IDs1..4 remain exclusively reserved for the existing manual captures.
  return 5+used++;
 }
};
}
