#pragma once
#include <array>
#include <span>
#include <vector>
#include <cstdint>
#include <algorithm>
namespace ufc3::gpu::shader_identification {
// Ring-thread owned. Hashes only select a row: compare every word and stage
// before reuse. Never retain failures; a later library association can resolve
// an initially unknown load. Direct mapping bounds retained memory.
template<class Entry> struct Cache {
 struct Row {uint64_t hash=0;uint32_t type=0;const Entry* entry=nullptr;std::vector<uint32_t> code;};
 std::array<Row,256> rows;
 const Entry* Find(uint32_t type,uint64_t hash,std::span<const uint32_t> code)const{
  const auto& row=rows[(hash^type)&255];
  return row.entry&&row.type==type&&row.hash==hash&&row.code.size()==code.size()&&
   std::equal(code.begin(),code.end(),row.code.begin())?row.entry:nullptr;
 }
 void Store(uint32_t type,uint64_t hash,std::span<const uint32_t> code,const Entry* entry){
  if(!entry||code.empty()||code.size()>4096)return;
  auto& row=rows[(hash^type)&255];row.hash=hash;row.type=type;row.entry=entry;
  row.code.assign(code.begin(),code.end());
 }
};
}
