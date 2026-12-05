#pragma once
#include <array>
#include <cstdint>
namespace ufc3::video_check {
// Independent ABI expectations. Accept only the mode selected at startup,
// not any arbitrary resolution returned by an export.
inline constexpr std::array<uint32_t,12> Expected(bool low){
 return {low?960u:1280u,low?540u:720u,0,1,1,0x42700000u,1,0x4Au,1,0,0,0};
}
template<class Word> bool MatchesMode(const Word* words,bool low){
 const auto expected=Expected(low);
 for(unsigned i=0;i<expected.size();++i)if(uint32_t(words[i])!=expected[i])return false;
 return true;
}
inline bool MatchesDisplay(uint32_t front,uint32_t display,bool low){
 const uint32_t expected=low?((960u<<16)|540u):((1280u<<16)|720u);
 return front==expected&&display==expected;
}
}
