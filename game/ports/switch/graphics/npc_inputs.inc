#pragma once
#include <cstdint>
#include <cstdio>
#include <span>
#include <string>
namespace ufc3::gpu::npc_capture {
inline bool Write(const std::string& path,const void* data,size_t bytes){
 FILE* f=std::fopen(path.c_str(),"wb");if(!f)return false;
 bool okay=std::fwrite(data,1,bytes,f)==bytes;if(std::fclose(f)!=0)okay=false;return okay;
}
inline uint32_t LinearBc3Bytes(const uint32_t* f){
 if((f[0]&3)!=2||(f[0]>>31)||(f[1]&63)!=20||((f[5]>>9)&3)!=1)return 0;
 const uint32_t width=(f[2]&8191)+1,height=((f[2]>>13)&8191)+1,pitch=((f[0]>>22)&511)*32;
 if(width>2048||height>2048||pitch<width||pitch>4096)return 0;
 const uint32_t bytes=(pitch/4)*((height+3)/4)*16,base=f[1]&0x1FFFF000;
 return base&&uint64_t(base)+bytes<=0x20000000ull?bytes:0;
}
// Manual captures1..4, opt-in automatic snapshots5..8. Preserve original bytes.
// Preserve the original bytes rather than recolouring
// the NPC or replacing her skin shader. Inputs distinguish a bad albedo from
// vertex-format/lighting errors, which the shaded image alone cannot do.
struct VertexHead {const uint8_t* data;uint32_t bytes,slot,endian,stride;};
inline bool Dump(unsigned capture,unsigned ps,unsigned vs,const uint32_t* fetch,std::span<const uint32_t> microcode,std::span<const VertexHead> vertices,const uint8_t* physical,const std::string& directory){
 static unsigned attempted=0;
 if(!capture||ps!=238||!fetch||!physical||attempted==capture)return false;
 attempted=capture;
 const std::string prefix=directory+"/npc_c"+std::to_string(capture);
 FILE* meta=std::fopen((prefix+"_inputs.txt").c_str(),"wb");if(!meta)return false;
 bool okay=std::fprintf(meta,"PS=%u VS=%u\nMicrocode is host little-endian u32. Texture/vertex bytes are unchanged guest physical memory.\n",ps,vs)>0;
 if(!microcode.empty()&&microcode.size()<=4096)okay=Write(prefix+"_vs.bin",microcode.data(),microcode.size_bytes())&&okay;
 for(unsigned slot=0;slot<2;++slot){
  const auto* f=fetch+slot*6;const uint32_t bytes=LinearBc3Bytes(f);
  if(!bytes)continue;
  okay=std::fprintf(meta,"t%u bytes=%u fetch=%08X,%08X,%08X,%08X,%08X,%08X\n",slot,bytes,f[0],f[1],f[2],f[3],f[4],f[5])>0&&okay;
  okay=Write(prefix+"_t"+std::to_string(slot)+".bc3",physical+(f[1]&0x1FFFF000),bytes)&&okay;
 }
 for(const auto& v:vertices){
  if(!v.data||!v.bytes)continue;
  const uint32_t size=v.bytes<512?v.bytes:512;
  okay=std::fprintf(meta,"v%u size=%u endian=%u stride=%u (head starts at rebased vmin)\n",v.slot,v.bytes,v.endian,v.stride)>0&&okay;
  okay=Write(prefix+"_v"+std::to_string(v.slot)+".bin",v.data,size)&&okay;
 }
 if(std::fclose(meta)!=0)okay=false;return okay;
}
}
