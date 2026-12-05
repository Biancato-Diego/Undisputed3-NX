#pragma once
#include "manual_vfetch.inc"
#include <array>
#include <cstdint>
#include <cstring>
namespace ufc3::gpu::batch {
// Metadata only: fetch addresses, endian, live vertices and constants are never cached here.
struct ManualPlan {
 bool ready=false;uint32_t valid=0;std::array<manual::Fetch,32> fetch{};
 template<class Words,class Patched,class Elements> void Build(const Words&o,const Patched&p,const Elements&e){
  valid=0;
  for(uint32_t i=0;i<32;++i)if(manual::Resolve(o,p,e,i,fetch[i]))valid|=uint32_t(1)<<i;
  ready=true;
 }
 bool Get(uint32_t i,manual::Fetch&out)const{if(i>=32||!(valid&(uint32_t(1)<<i)))return false;out=fetch[i];return true;}
};
template<unsigned N> struct Bindings {
 uint32_t valid=0;std::array<uint64_t,N> address{},size{};
 void Clear(){valid=0;}
 bool Changed(uint32_t slot,uint64_t a,uint64_t n){
  if(slot>=N)return true;const uint32_t bit=uint32_t(1)<<slot;
  if((valid&bit)&&address[slot]==a&&size[slot]==n)return false;
  valid|=bit;address[slot]=a;size[slot]=n;return true;
 }
};
struct DescriptorUpload {
 uint64_t work=~uint64_t(0),address=0;std::array<uint32_t,128> words{};
 bool Matches(uint64_t w,const void* data)const{return address&&w==work&&std::memcmp(words.data(),data,512)==0;}
 void Store(uint64_t w,uint64_t a,const void*data){work=w;address=a;std::memcpy(words.data(),data,512);}
};
struct Family {
 struct Entry{uint32_t vs=0,ps=0,draws=0;uint64_t ns=0;};
 std::array<Entry,128> rows{};uint32_t used=0;uint64_t frame=~uint64_t(0);
 void Add(uint32_t vs,uint32_t ps,uint64_t ns){
  for(uint32_t i=0;i<used;++i)if(rows[i].vs==vs&&rows[i].ps==ps){++rows[i].draws;rows[i].ns+=ns;return;}
  if(used<rows.size())rows[used++]={vs,ps,1,ns};
 }
};
}
