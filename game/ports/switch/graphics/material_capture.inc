#pragma once
#include <array>
#include <cstdint>
#include <string>
namespace ufc3::gpu::capture {
class MaterialBudget {
 public:
  bool Admit(int frame,uint64_t key){
    if(frame_!=frame){frame_=frame;used_=bytes_=0;}
    for(unsigned i=0;i<used_;++i)if(keys_[i]==key)return false;
    if(used_==keys_.size()||bytes_>=8*1024*1024)return false;
    keys_[used_++]=key;return true;
  }
  bool Commit(unsigned bytes){if(bytes>8*1024*1024-bytes_)return false;bytes_+=bytes;return true;}
 private:
  int frame_=-1;unsigned used_=0,bytes_=0;std::array<uint64_t,512> keys_{};
};
inline void HexWord(std::string& s,uint32_t value){
 constexpr char hex[]="0123456789ABCDEF";
 for(int n=28;n>=0;n-=4)s.push_back(hex[(value>>n)&15]);
 s.push_back(',');
}
}
