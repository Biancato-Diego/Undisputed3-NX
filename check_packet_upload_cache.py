"""Exact upload-cache lifecycle, collision and changed-memory regressions."""
from pathlib import Path
import subprocess,json,hashlib
root=Path(__file__).resolve().parent;work=root/'build/packet-upload-0100';work.mkdir(exist_ok=True)
cpp='''#include <cstdio>
#include <cstdlib>
#include <random>
#include "packet_upload_cache.inc"
using namespace ufc3::gpu::packet_cache;
void check(bool b){if(!b)std::abort();}
int main(){Cache c;std::vector<uint8_t> data(256*1024+1);std::mt19937 rng(100);unsigned cases=0;
 for(unsigned size:{1u,16u,256u,4096u,65536u,262144u}){
  for(unsigned i=0;i<size;++i)data[i]=uint8_t(rng());
  const uint64_t work=1000+size,hash=12345,gpu=0x123400000ull+size;
  check(!c.Find(work,hash,data.data(),size));c.Store(work,hash,data.data(),size,gpu);
  check(c.Find(work,hash,data.data(),size)==gpu);++cases;
  // Force identical hash while changing every byte in smaller packets and
  // both boundaries / random positions in larger packets.
  for(unsigned i=0;i<(size<=4096?size:4096u);++i){unsigned pos=i==0?0:i==1?size-1:rng()%size;
   data[pos]^=255;check(!c.Find(work,hash,data.data(),size));data[pos]^=255;
   check(c.Find(work,hash,data.data(),size)==gpu);++cases;
  }
  check(!c.Find(work,hash+32,data.data(),size)); // same bucket, different hash
  check(!c.Find(work,hash,data.data(),size-1));
  check(!c.Find(work+1,hash,data.data(),size));
  check(!c.Find(work,hash,data.data(),size)); // returning to an old work still invalid
  c.Store(work,hash,data.data(),size,gpu+256);check(c.Find(work,hash,data.data(),size)==gpu+256);
 }
 for(unsigned it=0;it<100000;++it){
  uint64_t work=it/100,hash=rng()%128,gpu=0x4000000ull+it*256;
  unsigned size=4*(1+rng()%1024);for(unsigned i=0;i<size;++i)data[i]=uint8_t(rng());
  c.Store(work,hash,data.data(),size,gpu);check(c.Find(work,hash,data.data(),size)==gpu);
  data[rng()%size]^=1;check(!c.Find(work,hash,data.data(),size));++cases;
 }
 c.Store(4,1,data.data(),262145,0x10000);check(!c.Find(4,1,data.data(),262145));
 c.Store(4,1,data.data(),0,0x10000);check(!c.Find(4,1,data.data(),0));
 Cache other;check(!other.Find(4,1,data.data(),256));
 printf("%u\\n",cases);
}
'''
(work/'test.cpp').write_text(cpp)
args=['C:/BuildTools/VC/Tools/Llvm/x64/bin/clang-cl.exe','/nologo','/std:c++20','/EHsc','/O2','/I'+str(root/'game/ports/switch/graphics'),str(work/'test.cpp'),'/Fe:'+str(work/'test.exe')]
(work/'build.cmd').write_text('@echo off\ncd /d "%~dp0"\ncall "C:/BuildTools/VC/Auxiliary/Build/vcvars64.bat" >nul\n'+subprocess.list2cmdline(args)+'\n')
p=subprocess.run(['cmd.exe','/d','/c',str(work/'build.cmd')],capture_output=True,text=True);assert p.returncode==0,p.stdout+p.stderr
cases=int(subprocess.check_output([str(work/'test.exe')],cwd=work,text=True))
r=dict(result='PASS',version='0.100.0',cases=cases,all_bytes_verified_on_hit=True,forced_hash_collisions_rejected=True,changed_memory_same_address_rejected=True,new_work_invalidates_all_gpu_addresses=True,return_to_old_work_still_invalid=True,cache_is_per_renderer=True,size_cap=262144,entry_limit=32,source_sha256=hashlib.sha256((root/'game/ports/switch/graphics/packet_upload_cache.inc').read_bytes()).hexdigest(),hardware_hits_or_fps_verified=False)
(root/'reports/packet-upload-host-0.100.json').write_text(json.dumps(r,indent=2));print(json.dumps(r,indent=2))
