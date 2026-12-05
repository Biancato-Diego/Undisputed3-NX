#pragma once
#include <array>
#include <cstdint>
#include <cstdio>
#include <cctype>
#include <limits>
namespace ufc3::gpu::preferences {
using Values=std::array<uint32_t,13>;
inline const char* paths[2]={"sdmc:/switch/ufc3/graphics_settings.cfg","sdmc:/switch/ufc3/graphics_settings.backup.cfg"};
struct Record {Values values{};uint64_t sequence=0;};
inline bool Valid(const Values& v){
 const uint32_t max[]={3,1,1,1,1,1,3,2,1,1,1,3,1};
 for(unsigned i=0;i<v.size();++i)if(v[i]>max[i])return false;
 return v[7]>=1;
}
inline uint32_t Checksum(const Record& r){
 uint32_t h=2166136261u;
 for(unsigned i=0;i<8;++i)h=(h^uint8_t(r.sequence>>(i*8)))*16777619u;
 for(uint32_t v:r.values)h=(h^v)*16777619u;
 return h;
}
inline bool Read(unsigned slot,Record& out){
 if(slot>=2)return false;
 FILE* f=std::fopen(paths[slot],"rb");if(!f)return false;
 Record r;unsigned long long seq=0;unsigned sum=0;auto& v=r.values;
 const int n=std::fscanf(f,"UFC3GRAPHICS1 %llu %x\nprofile=%u\ncrowd=%u\nedge_aa=%u\nfxaa=%u\nbilinear=%u\nfsr=%u\ntextures=%u\nqueued=%u\nshow_fps=%u\nvsync=%u\nframeskip=%u\nfsr_diagnostic=%u\nauto_fps=%u",&seq,&sum,&v[0],&v[1],&v[2],&v[3],&v[4],&v[5],&v[6],&v[7],&v[8],&v[9],&v[10],&v[11],&v[12]);
 int tail;do{tail=std::fgetc(f);}while(tail!=EOF&&std::isspace(static_cast<unsigned char>(tail)));
 const bool io_ok=std::ferror(f)==0;std::fclose(f);r.sequence=seq;
 if(n!=15||tail!=EOF||!io_ok||!r.sequence||!Valid(v)||Checksum(r)!=sum)return false;
 out=r;return true;
}
inline bool Load(Values& values){
 Record a,b;bool av=Read(0,a),bv=Read(1,b);if(!av&&!bv)return false;
 values=(!bv||(av&&a.sequence>=b.sequence))?a.values:b.values;return true;
}
inline bool Save(const Values& values){
 if(!Valid(values))return false;
 Record a,b;const bool av=Read(0,a),bv=Read(1,b);
 const Record* newest=!bv?(av?&a:nullptr):(!av||b.sequence>a.sequence?&b:&a);
 if(newest&&newest->values==values)return true;
 if(newest&&newest->sequence==std::numeric_limits<uint64_t>::max())return false;
 // Write the older slot only. A partial write or power loss leaves the
 // newest verified record intact; Load ignores damaged/truncated records.
 const unsigned slot=!av?0:!bv?1:a.sequence<=b.sequence?0:1;
 Record next{values,newest?newest->sequence+1:1};
 FILE* f=std::fopen(paths[slot],"wb");if(!f)return false;const auto& v=values;
 bool okay=std::fprintf(f,"UFC3GRAPHICS1 %llu %08X\nprofile=%u\ncrowd=%u\nedge_aa=%u\nfxaa=%u\nbilinear=%u\nfsr=%u\ntextures=%u\nqueued=%u\nshow_fps=%u\nvsync=%u\nframeskip=%u\nfsr_diagnostic=%u\nauto_fps=%u\n",static_cast<unsigned long long>(next.sequence),Checksum(next),v[0],v[1],v[2],v[3],v[4],v[5],v[6],v[7],v[8],v[9],v[10],v[11],v[12])>0;
 if(std::fclose(f)!=0)okay=false;
 Record checked;return okay&&Read(slot,checked)&&checked.sequence==next.sequence&&checked.values==values;
}
}
