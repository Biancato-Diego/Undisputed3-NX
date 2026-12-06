#pragma once
#include <cstdio>
#include <cstdint>
#include <span>
#include <string>
namespace ufc3::gpu::capture {
struct Chunk {uint32_t tag;const void* data;uint32_t bytes;};
// One streaming archive per explicit capture, no full-scene RAM copy.
struct MeshArchive {
 static constexpr uint64_t kLimit=64ull<<20;
 static constexpr uint64_t kRecordLimit=8ull<<20;
 FILE* file=nullptr;unsigned capture=0,records=0,omitted=0;uint64_t bytes=0;bool failed=false;
 std::string path;
 ~MeshArchive(){if(file)std::fclose(file);}
 void Begin(const std::string& folder,unsigned id){
  if(capture==id)return;
  Finish();capture=id;records=omitted=0;bytes=0;failed=false;path=folder+"/objetos_c"+std::to_string(id)+".bin";
 }
 bool Finish(){
  if(!file)return !failed;
  if(std::fclose(file)!=0)failed=true;file=nullptr;
  FILE* check=std::fopen(path.c_str(),"rb");
  if(!check)failed=true;
  else {if(std::fseek(check,0,SEEK_END)!=0||uint64_t(std::ftell(check))!=bytes)failed=true;std::fclose(check);}
  return !failed;
 }
 bool Save(const std::string& folder,unsigned id,std::span<const uint32_t> info,std::span<const Chunk> chunks,uint64_t& offset){
  Begin(folder,id);
  uint64_t size=16+info.size_bytes();
  for(const auto& c:chunks){if(c.bytes&&!c.data){failed=true;return false;}size+=8ull+c.bytes;}
  if(size>kRecordLimit||size>kLimit-bytes||records>=2048){++omitted;return false;}
  if(failed)return false;
  if(!file){file=std::fopen(path.c_str(),"wb");if(!file){failed=true;return false;}}
  offset=bytes;
  const uint32_t header[]={0x314A424F,uint32_t(size),uint32_t(info.size()),uint32_t(chunks.size())}; // OBJ1
  auto write=[&](const void* data,size_t count){if(count&&std::fwrite(data,1,count,file)!=count)failed=true;};
  write(header,sizeof(header));write(info.data(),info.size_bytes());
  for(const auto& c:chunks){const uint32_t h[]={c.tag,c.bytes};write(h,sizeof(h));write(c.data,c.bytes);}
  if(failed)return false;bytes+=size;++records;return true;
 }
};
inline MeshArchive meshes;
}
