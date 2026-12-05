#pragma once
#include <atomic>
#include <cstdint>
#include <cstdio>
namespace ufc3::language {
inline std::atomic<uint32_t> active{9},requested{9};
inline std::atomic<bool> save_failed{false};
inline const char* preference_path="sdmc:/switch/ufc3/language.cfg";
inline bool Valid(uint32_t value){return value==1||value==9;}
inline uint32_t Load(){
 uint32_t value=9;
 if(FILE* f=std::fopen(preference_path,"rb")){
  char bytes[3]{};const size_t n=std::fread(bytes,1,3,f);std::fclose(f);
  if(n==2&&bytes[1]=='\n'&&(bytes[0]=='1'||bytes[0]=='9'))value=uint32_t(bytes[0]-'0');
 }
 active.store(value);requested.store(value);save_failed.store(false);return value;
}
inline bool Choose(uint32_t value){
 if(!Valid(value))return false;
 bool okay=false;
 if(FILE* f=std::fopen(preference_path,"wb")){
  const char bytes[]={char('0'+value),'\n'};
  okay=std::fwrite(bytes,1,2,f)==2;okay=(std::fflush(f)==0)&&okay;okay=(std::fclose(f)==0)&&okay;
 }
 save_failed.store(!okay);
 if(okay)requested.store(value);return okay;
}
inline bool English(){return active.load()==1;}
inline bool RestartNeeded(){return requested.load()!=active.load();}
}
