"""Execute the production cache key and hit condition across sampler dimensions."""
from pathlib import Path
import subprocess,json,hashlib
root=Path(__file__).resolve().parent;work=root/'build/texture-fetch-cache';work.mkdir(exist_ok=True)
source=(root/'game/ports/switch/graphics/dibujos.cpp').read_text()
begin=source.index('inline uint64_t ClaveFetch(');end=source.index('\n}',begin)+2
key=source[begin:end]
begin=source.index('      if (!(fotograma_ <= cache.valido_hasta')
end=source.index(' {',begin)
condition=source[begin:end].removeprefix('      if (')[:-1]
cpp='''#include <array>
#include <cstdint>
#include <cstring>
#include <cstdio>
#include <cstdlib>
'''+key+'''
struct Entry{std::array<uint32_t,6> fetch{};uint64_t valido_hasta=0,generacion=0;uint32_t ranura=0;};
std::array<Entry,512> slots;
uint64_t fotograma_=1,generacion_texturas_=1;unsigned calls=0;
uint32_t query(const uint32_t* fetch,uint16_t type,bool old) {
 // The exact production cache hit condition; only preparation is stubbed.
 auto& cache=slots[ClaveFetch(fetch,old?0:type)&511];
 if ('''+condition+''') {
  ++calls;cache.valido_hasta=fotograma_;cache.generacion=generacion_texturas_;
  std::memcpy(cache.fetch.data(),fetch,sizeof(cache.fetch));
  // Actual 2D fetch: 2D yields an image, cube rejects it, 3D uses stacked upload.
  cache.ranura=type==14?2:type==13?203:101;
 }
 return cache.ranura;
}
int main(){unsigned cases=0;uint32_t fetch[6]={0x80804802,0x131fd006,0x0059e4ff,0xa80c14,3,0x400};
 slots={};if(query(fetch,14,true)!=2||query(fetch,12,true)!=2)std::abort();
 // A real image remains incorrectly replaced by the preceding cube's empty image above.
 slots={};if(query(fetch,14,false)!=2||query(fetch,12,false)!=101||query(fetch,13,false)!=203)std::abort();
 for(unsigned seed=0;seed<8192;++seed){
  fetch[1]=0x10000000+seed*4096;slots={};
  for(auto type:{12,13,14})for(auto next:{12,13,14}){
   auto a=ClaveFetch(fetch,type)&511,b=ClaveFetch(fetch,next)&511;
   if((a==b)!=(type==next))std::abort();++cases;
  }
  for(auto type:{14,12,13,12,14,13}){
   auto expected=type==14?2:type==13?203:101;
   if(query(fetch,type,false)!=expected)std::abort();++cases;
  }
  unsigned before=calls;query(fetch,13,false);if(calls!=before)std::abort();++cases;
  ++generacion_texturas_;query(fetch,13,false);if(calls!=before+1)std::abort();++cases;
  ++fotograma_;query(fetch,13,false);if(calls!=before+2)std::abort();++cases;
 }
 std::printf("%u\\n",cases);
}'''
(work/'check.cpp').write_text(cpp)
args=['C:/BuildTools/VC/Tools/Llvm/x64/bin/clang-cl.exe','/nologo','/std:c++20','/EHsc','/O2',str(work/'check.cpp'),'/Fe:'+str(work/'check.exe')]
(work/'build.cmd').write_text('@echo off\ncd /d "%~dp0"\ncall "C:/BuildTools/VC/Auxiliary/Build/vcvars64.bat" >nul\n'+subprocess.list2cmdline(args)+'\n')
p=subprocess.run(['cmd.exe','/d','/c',str(work/'build.cmd')],capture_output=True,text=True);assert p.returncode==0,p.stdout+p.stderr
p=subprocess.run([str(work/'check.exe')],capture_output=True,text=True);assert p.returncode==0,p.stdout+p.stderr
report=dict(result='PASS',cases=int(p.stdout),old_cross_dimension_empty_texture_reproduced=True,
 production_key_sha256=hashlib.sha256(key.encode()).hexdigest(),production_hit_condition_used=True,
 dimension_transition_cases=True,generation_and_frame_invalidation=True,actual_switch_fight_verified=False)
(root/'reports/texture-fetch-cache-host-candidate.json').write_text(json.dumps(report,indent=2));print(json.dumps(report,indent=2))
