#pragma once
#include <atomic>
#include <cstdio>
namespace ufc3::gpu::video {
constexpr const char* kPath="sdmc:/switch/ufc3/video540.flag";
inline const char* resolution_path="sdmc:/switch/ufc3/render_resolution.cfg";
inline std::atomic<bool> applied_low{false},save_failed{false};
// No UI or file can enable the unsafe canvas. Keep the cached value addressable
// for the existing low-level emulator tests of the video-query ABI.
namespace detail { inline std::atomic<bool> unsafe_canvas_test{false}; }
inline bool Read540(){return detail::unsafe_canvas_test.load(std::memory_order_relaxed);}
// Snapshot once: changing the menu never resizes guest targets during a fight.
inline bool Startup540(){static const bool value=Read540();return value||applied_low.load(std::memory_order_relaxed);}
inline std::atomic<int> requested{-1};
inline int SavedResolution(){
 FILE* f=std::fopen(resolution_path,"rb");if(!f)return 720;
 char s[5]={};const auto n=std::fread(s,1,sizeof(s),f);const bool okay=std::ferror(f)==0;std::fclose(f);
 return okay&&n==4&&s[0]=='5'&&s[1]=='4'&&s[2]=='0'&&s[3]=='\n'?540:720;
}
// Called once after the 720p device preflight, before the title is resumed.
// Menu changes persist the NEXT launch; never resize live game resources.
inline void Configure(){const bool low=SavedResolution()==540;applied_low.store(low);requested.store(low?1:0);}
inline bool Requested540(){const int v=requested.load();return v<0?Startup540():v!=0;}
inline bool Toggle(){
 const bool low=!Requested540();FILE* f=std::fopen(resolution_path,"wb");if(!f){save_failed=true;return false;}
 bool okay=std::fputs(low?"540\n":"720\n",f)>=0;if(std::fclose(f)!=0)okay=false;
 save_failed=!okay;if(okay)requested.store(low?1:0);return okay;
}
inline unsigned Width(){return Startup540()?960:1280;}
inline unsigned Height(){return Startup540()?540:720;}
}
