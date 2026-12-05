// Checked output of a completed GPU readback, also exercised by the host test.
#pragma once
#include <cerrno>
#include <cstdio>
#include <cstring>
#include <cstdint>
#include <vector>
namespace ufc3::gpu::capture {
inline bool WritePpm(const char* path, const uint8_t* rgba, uint32_t width, uint32_t height, int& error) {
  error = 0;
  if (!rgba || !width || !height || width > 288 || height > 160) { error = EINVAL; return false; }
  char header[64];
  const int length = std::snprintf(header,sizeof(header),"P6\n%u %u\n255\n",width,height);
  std::vector<uint8_t> rgb(size_t(width)*height*3);
  for(size_t i=0;i<size_t(width)*height;++i) std::memcpy(rgb.data()+i*3,rgba+i*4,3);
  FILE* file = std::fopen(path,"wb");
  if (!file) { error = errno; return false; }
  bool okay = std::fwrite(header,1,size_t(length),file)==size_t(length) &&
              std::fwrite(rgb.data(),1,rgb.size(),file)==rgb.size();
  if (!okay) error = errno ? errno : EIO;
  if (std::fclose(file)!=0) { okay=false;error=errno ? errno : EIO; }
  if (!okay) return false;
  // Reopen the actual SD file: queuing work or writing a header is not success.
  file=std::fopen(path,"rb");
  if(!file) { error=errno;return false; }
  char actual[64]{};
  okay=std::fread(actual,1,size_t(length),file)==size_t(length) &&
       std::memcmp(header,actual,size_t(length))==0 && std::fseek(file,0,SEEK_END)==0 &&
       std::ftell(file)==long(size_t(length)+rgb.size());
  if(std::fclose(file)!=0)okay=false;
  if(!okay)error=EIO;
  return okay;
}
}
