"""Differential constant writes and production texture predicate; no GPU timings."""
from pathlib import Path
import subprocess,json,hashlib,re,collections
r=Path(__file__).resolve().parent;w=r/'build/cpu-draw-cache-0130';w.mkdir(exist_ok=True)
before=(r/'build/dibujos-before-0.130.cpp').read_text()
current=(r/'game/ports/switch/graphics/dibujos.cpp').read_text()
a=before.index('uint32_t EmpujarDiferencias(');b=before.index('\n}\n',a)+3
old=before[a:b].replace('EmpujarDiferencias(','Old(')
a=current.index('  const auto* cached_bindings=');b=current.index('  if(cached_bindings)',a)
predicate=current[a:b].replace('TexturasPrevias','Row')+'return cached_bindings;'
assert 'texture_bindings_.Clear();' in current
cpp=r'''
#include "cpu_draw_cache.inc"
#include <vector>
#include <random>
#include <cmath>
#include <cstdio>
#include <cstdlib>
using namespace ufc3::gpu::cpu_draw;
using DkCmdBuf=int;using DkGpuAddr=uint64_t;
unsigned checks=0,old_calls=0,new_calls=0;
void Check(bool b){++checks;if(!b){std::printf("FAIL %u\n",checks);std::abort();}}
std::array<uint32_t,1024> gpu{};
void dkCmdBufPushConstants(int,uint64_t,uint32_t size,uint32_t off,uint32_t bytes,const void* data){
 Check(off%16==0&&bytes%16==0&&off+bytes<=size);
 std::memcpy(reinterpret_cast<uint8_t*>(gpu.data())+off,data,bytes);
}
'''+old+r'''
struct SamplerShader{uint32_t registro;};
struct Shader{std::vector<SamplerShader> samplers;};
struct Row{const Shader* ps=nullptr;uint64_t trabajo=0,generacion=0,valido_hasta=0;bool toca_coches=false;
 uint32_t dir_coches=0;std::array<uint32_t,192>fetch{};uint32_t answer=0;};
const Row* Find(Recent<Row>& texture_bindings_,const Shader* ps,uint64_t trabajo_,uint64_t generacion_texturas_,uint64_t fotograma_,uint32_t dir_coches,const std::array<uint32_t,192>&fetch){
 const uint32_t kRegFetch=0;const uint32_t*r=fetch.data();
'''+predicate+r'''
}
int main(){
 std::mt19937 rng(130);
 for(unsigned test=0;test<20000;++test){
  std::array<uint32_t,1024> actual{},shadow{};
  for(unsigned i=0;i<1024;++i)actual[i]=shadow[i]=rng();
  for(unsigned j=0;j<test%150;++j)actual[rng()%1024]^=1u<<(rng()%32);
  unsigned first=rng()%257,last=rng()%257;if(first>last)std::swap(first,last);
  auto old_shadow=shadow,new_shadow=shadow;uint64_t calls=0;
  gpu=shadow;Old(0,0,4096,actual.data(),old_shadow.data(),first*16,last*16,calls);
  const auto old_gpu=gpu;old_calls+=unsigned(calls);unsigned emitted=0;gpu=shadow;
  auto pushed=PushRuns(actual.data(),new_shadow.data(),first*16,last*16,[&](uint32_t off,uint32_t bytes,const void*data){
   Check(off>=first*16&&off+bytes<=last*16);++emitted;
   dkCmdBufPushConstants(0,0,4096,off,bytes,data);
  });
  Check(gpu==old_gpu&&new_shadow==old_shadow);Check(emitted<=calls);new_calls+=emitted;
  Check(pushed<=last-first);
 }
 for(unsigned exponent=0;exponent<64;++exponent)for(unsigned test=0;test<1000;++test){
  uint32_t info=(rng()&~(63u<<20))|(exponent<<20),expected=0;
  const float reference=std::ldexp(1.0f,exponent<32?int(exponent):int(exponent)-64);
  std::memcpy(&expected,&reference,4);Check(ColorScaleBits(info)==expected);
 }
 Shader s,t;for(unsigned i=0;i<32;++i)s.samplers.push_back({i});
 Recent<Row> cache;Row key;key.ps=&s;key.trabajo=3;key.generacion=11;key.valido_hasta=100;key.dir_coches=123;key.answer=77;
 for(auto&x:key.fetch)x=rng();
 Check(!Find(cache,&s,3,11,50,123,key.fetch));cache.Insert()=key;
 Check(Find(cache,&s,3,11,50,123,key.fetch)->answer==77);
 for(unsigned word=0;word<192;++word)for(unsigned bit=0;bit<32;++bit){
  auto modified=key.fetch;modified[word]^=1u<<bit;Check(!Find(cache,&s,3,11,50,123,modified));
 }
 Check(!Find(cache,&t,3,11,50,123,key.fetch));Check(!Find(cache,&s,4,11,50,123,key.fetch));
 Check(!Find(cache,&s,3,12,50,123,key.fetch));Check(!Find(cache,&s,3,11,101,123,key.fetch));
 Check(!Find(cache,&s,3,11,50,124,key.fetch));
 cache.Clear();key.toca_coches=true;cache.Insert()=key;Check(!Find(cache,&s,3,11,50,123,key.fetch));key.toca_coches=false;
 cache.Clear();for(unsigned i=0;i<8;++i){key.answer=i;key.fetch[0]=i;cache.Insert()=key;}
 for(unsigned i=0;i<8;++i){auto fetch=key.fetch;fetch[0]=i;Check(Find(cache,&s,3,11,50,123,fetch)->answer==i);}
 key.fetch[0]=99;cache.Insert()=key;auto fetch=key.fetch;fetch[0]=0;Check(!Find(cache,&s,3,11,50,123,fetch));
 cache.Clear();Check(!Find(cache,&s,3,11,50,123,key.fetch));
 Check(new_calls<old_calls);
 std::printf("PASS %u checks;20000 differential updates;64000 exact exponent cases;6144 fetch mutations;commands %u -> %u\n",checks,old_calls,new_calls);
}
'''
(w/'test.cpp').write_text(cpp)
args=['C:/BuildTools/VC/Tools/Llvm/x64/bin/clang-cl.exe','/nologo','/std:c++20','/EHsc','/O2','/I'+str(r/'game/ports/switch/graphics'),'test.cpp','/Fe:test.exe']
(w/'build.cmd').write_text('@echo off\ncd /d "%~dp0"\ncall "C:/BuildTools/VC/Auxiliary/Build/vcvars64.bat" >nul\n'+subprocess.list2cmdline(args)+'\n')
p=subprocess.run(['cmd.exe','/d','/c',str(w/'build.cmd')],capture_output=True,text=True);assert p.returncode==0,p.stdout+p.stderr
p=subprocess.run([str(w/'test.exe')],capture_output=True,text=True);assert p.returncode==0,p.stdout+p.stderr
print(p.stdout.strip())
proof=dict(result='PASS',version='0.130.0',output=p.stdout.strip(),differential_updates=20000,color_exponent_cases=64000,fetch_mutations=6144,production_predicate_executed=True,gpu_writes_modeled=True,hardware_fps_verified=False,
 sources={name:hashlib.sha256((r/name).read_bytes()).hexdigest() for name in ['game/ports/switch/graphics/cpu_draw_cache.inc','game/ports/switch/graphics/dibujos.cpp','game/ports/switch/graphics/include/rex/x360/deko/render.h','prepare_cpu_draw_cache.py']})
(r/'reports/cpu-draw-cache-host-0.130.json').write_text(json.dumps(proof,indent=2))
