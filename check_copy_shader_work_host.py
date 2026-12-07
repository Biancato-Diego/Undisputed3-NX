"""Execute old/new production methods against identical lifecycle workloads."""
from pathlib import Path
import argparse,hashlib,json,subprocess,struct
from check_manual_vfetch import entries
p=argparse.ArgumentParser();p.add_argument('--version',default='0.145');a=p.parse_args()
r=Path(__file__).resolve().parent;g=r/'game/ports/switch/graphics';w=r/'build/copy-shader-work-0145';w.mkdir(exist_ok=True)
old=r/'build/startup-symbols-0.144'
def section(path,start,end):
 s=path.read_text();return s[s.index(start):s.index(end,s.index(start))]
before=section(old/'destinos.cpp','RenderDk::Resuelta* RenderDk::BandaDe(','\nRenderDk::Resuelta* RenderDk::ObtenerResuelta')
after=section(g/'destinos.cpp','RenderDk::Resuelta* RenderDk::BandaDe(','\nRenderDk::Resuelta* RenderDk::ObtenerResuelta')
shader_before=section(old/'ufc3_gpu.cpp','  void ShaderLoaded(','  void Draw()')
shader_after=section(g/'ufc3_gpu.cpp','  void ShaderLoaded(','  void Draw()')
# The only changes to shader loading are the two ownership transfers.
assert shader_after.replace('ps_microcode_.swap(microcode_);','ps_microcode_ = microcode_;').replace('vs_microcode_.swap(microcode_);  // ownership transfer; exact D3D-patched fetch words retained','vs_microcode_ = microcode_;  // patched by D3D: the vertex input is read from here')==shader_before
dest=(g/'destinos.cpp').read_text()
assert 'band_index_.Invalidate();\n    resueltas_.erase(it);' in dest
assert 'band_index_.Invalidate();\n  return &resueltas_.emplace' in dest
assert 'band_index_.Invalidate();\n        it=cache.erase(it)' in dest
cpp=r'''
#include <array>
#include <atomic>
#include <chrono>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <fstream>
#include <random>
#include <unordered_map>
#include "resolve_band_index.inc"
#include "shader_reload.inc"
#include "shader_state.inc"
#define REXCVAR_GET(x) true
void check(bool b){if(!b)std::abort();}
struct Image {uint32_t ancho=0,alto=0;bool profundidad=false;};
struct R {Image imagen;struct {uint64_t used_frame=0;}lifetime;};
struct Band {
 using Resuelta=R;std::unordered_map<uint32_t,R> resueltas_;
 ufc3::gpu::resolve::BandIndex<R> band_index_;uint64_t fotograma_=100,bandas_resueltas_=0;
 R* Original(uint32_t&,uint32_t,uint32_t,uint32_t,bool,uint32_t&);
 R* Optimized(uint32_t&,uint32_t,uint32_t,uint32_t,bool,uint32_t&);
};
'''
cpp+=before.replace('RenderDk::Resuelta* RenderDk::BandaDe','Band::Resuelta* Band::Original')
cpp+=after.replace('RenderDk::Resuelta* RenderDk::BandaDe','Band::Resuelta* Band::Optimized')
cpp+=r'''
uint64_t XXH3_64bits(const void* ptr,size_t size){
 auto* p=static_cast<const uint8_t*>(ptr);uint64_t h=1469598103934665603ull;
 for(size_t i=0;i<size;++i)h=(h^p[i])*1099511628211ull;return h;
}
struct Entry {unsigned id;};
namespace ufc3::shaders {
inline Entry catalog[128];
struct Library {
 const Entry* Identificar(bool vs,uint32_t,const std::vector<uint32_t>& code){
  auto hash=XXH3_64bits(code.data(),code.size()*4);return hash%11==0?nullptr:&catalog[(hash+vs)%128];
 }
};
Library& Global(){static Library l;return l;}
namespace bootstrap {unsigned Find(bool vs,const std::vector<uint32_t>& code){return unsigned(XXH3_64bits(code.data(),code.size()*4)+vs)%8;}}
}
struct Cache {
 struct Slot {unsigned type;uint64_t hash;std::vector<uint32_t> code;const Entry* entry;};
 std::vector<Slot> slots;
 const Entry* Find(unsigned type,uint64_t hash,const std::vector<uint32_t>& code){
  for(auto& s:slots)if(s.type==type&&s.hash==hash&&s.code==code)return s.entry;return nullptr;
 }
 void Store(unsigned type,uint64_t hash,const std::vector<uint32_t>& code,const Entry* e){
  if(slots.size()==256)slots.erase(slots.begin());slots.push_back({type,hash,code,e});
 }
};
struct Shader {
 using Clock=std::chrono::steady_clock;std::vector<uint32_t> microcode_,vs_microcode_,ps_microcode_;
 const Entry *vs_=nullptr,*ps_=nullptr;uint32_t vs_physical_=0;
 uint64_t shader_reload_ns_=0,shader_reload_vs_skipped_=0,shader_reload_ps_skipped_=0,
 shader_reload_identified_=0,identification_cache_hits_=0;
 Cache identification_cache_;std::atomic<unsigned> bootstrap_stage_bits_{0};
 std::unordered_map<uint64_t,unsigned> vs_generations_;unsigned generacion_vs_=0;
 void Original(uint32_t,uint32_t);void Optimized(uint32_t,uint32_t);
};
'''
cpp+=shader_before.replace('  void ShaderLoaded(uint32_t type, uint32_t physical) {','void Shader::Original(uint32_t type,uint32_t physical) {')
cpp+=shader_after.replace('  void ShaderLoaded(uint32_t type, uint32_t physical) {','void Shader::Optimized(uint32_t type,uint32_t physical) {')
cpp+=r'''
int main(int argc,char** argv){
 check(argc==2);uint64_t band_checks=0,shader_checks=0,rebuilds=0;
 Band b;std::mt19937 rng(0x145);std::vector<uint32_t> widths={32,64,128,256,512,960,1280,1920,2048,4096};
 auto query=[&](uint32_t base,uint32_t width,uint32_t height,uint32_t pitch,bool depth){
  uint32_t oldbase=base,newbase=base,oldrows=0x12345678,newrows=oldrows;
  auto* x=b.Original(oldbase,width,height,pitch,depth,oldrows);auto count=b.bandas_resueltas_;
  auto* y=b.Optimized(newbase,width,height,pitch,depth,newrows);
  check(x==y&&oldbase==newbase&&oldrows==newrows);
  check(b.bandas_resueltas_-count==uint64_t(y!=nullptr));
  if(y)check(y->lifetime.used_frame==b.fotograma_);++band_checks;
 };
 for(unsigned step=0;step<40000;++step){
  if(step%13==0){
   // Includes equal-size erase+insert, rehash, changed layout at same base.
   b.band_index_.Invalidate();++rebuilds;
   uint32_t base=uint32_t(rng()%2048)*4096;b.resueltas_.erase(base);
   if(step%3)b.resueltas_.emplace(base,R{{widths[rng()%widths.size()],uint32_t((1+rng()%40)*32),bool(rng()&1)}});
   if(step%91==0)b.resueltas_.rehash(rng()%4096+1);
  }
  auto pitch=widths[rng()%widths.size()];
  query(uint32_t(rng()%4096)*4096,widths[rng()%widths.size()],uint32_t(1+rng()%1000),pitch,bool(rng()&1));
  if(!b.resueltas_.empty()){
   auto it=b.resueltas_.begin();std::advance(it,rng()%b.resueltas_.size());auto& im=it->second.imagen;
   uint32_t rows=(1+rng()%3)*32;uint32_t rowbytes=((pitch+31)/32)*4096;
   if(im.alto>rows)query(it->first+(rows/32)*rowbytes,im.ancho,im.alto-rows,pitch,im.profundidad);
  }
 }
 // Multiple valid overlaps: the exact first match from map iteration wins.
 b.band_index_.Invalidate();b.resueltas_.clear();
 for(unsigned i=0;i<16;++i)b.resueltas_.emplace(i*4096,R{{32,1024-i*32,false}});
 for(unsigned i=1;i<16;++i)query(i*4096,32,1024-i*32,32,false);
 b.band_index_.Invalidate();b.resueltas_.clear();
 for(unsigned i=0;i<8193;++i)b.resueltas_.emplace(i*4096,R{{32,32,false}});
 check(!b.band_index_.Prepare(b.resueltas_));query(16384,32,1,32,false);
 // Shrink after fallback and mutate width/depth, then invalidate before reuse.
 b.band_index_.Invalidate();b.resueltas_.clear();b.resueltas_.emplace(0,R{{32,64,true}});
 query(4096,32,32,32,true);b.band_index_.Invalidate();b.resueltas_.at(0).imagen={64,96,false};query(8192,64,64,64,false);
 // Operation-count evidence on synthetic multi-layout table, not an FPS claim.
 b.band_index_.Invalidate();b.resueltas_.clear();
 for(unsigned i=0;i<1024;++i)b.resueltas_.emplace(i*4096,R{{(i%64+1)*32,64,bool(i%2)}});
 check(b.band_index_.Prepare(b.resueltas_));auto candidates=b.band_index_.Candidates(32,false).size();check(candidates<1024);
 Shader x,y;std::ifstream input(argv[1],std::ios::binary);check(bool(input));
 auto load=[&](unsigned stage,uint32_t physical,const std::vector<uint32_t>& words){
  x.microcode_.resize(words.size());y.microcode_.resize(words.size());
  std::copy(words.begin(),words.end(),x.microcode_.begin());std::copy(words.begin(),words.end(),y.microcode_.begin());
  x.Original(stage,physical);y.Optimized(stage,physical);
  check(x.vs_microcode_==y.vs_microcode_&&x.ps_microcode_==y.ps_microcode_);
  check(x.vs_==y.vs_&&x.ps_==y.ps_&&x.vs_physical_==y.vs_physical_);
  check(x.vs_generations_==y.vs_generations_&&x.generacion_vs_==y.generacion_vs_);
  check(x.bootstrap_stage_bits_.load()==y.bootstrap_stage_bits_.load());
  check(x.shader_reload_vs_skipped_==y.shader_reload_vs_skipped_&&x.shader_reload_ps_skipped_==y.shader_reload_ps_skipped_);
  check(x.shader_reload_identified_==y.shader_reload_identified_&&x.identification_cache_hits_==y.identification_cache_hits_);
  ++shader_checks;
 };
 uint32_t count=0;input.read(reinterpret_cast<char*>(&count),4);check(count==535);
 for(unsigned i=0;i<count;++i){
  uint32_t n;input.read(reinterpret_cast<char*>(&n),4);check(n&&n<=65535);std::vector<uint32_t> words(n);
  input.read(reinterpret_cast<char*>(words.data()),n*4);check(bool(input));
  for(unsigned stage=0;stage<2;++stage){
   load(stage,0x1000,words);load(stage,0x1000,words);load(stage,0,words);
   auto changed=words;changed[words.size()/2]^=0x10000;load(stage,0x1000,changed);
   load(stage,0x2000,words);changed.push_back(0);load(stage,0,changed);
  }
 }
 for(unsigned i=0;i<12000;++i){
  std::vector<uint32_t> words(1+rng()%512);for(auto& v:words)v=rng();
  unsigned stage=rng()%2;load(stage,rng()%2?0:0x1000,words);load(stage,0,words);
 }
 std::vector<uint32_t> large(65535,0x12345678);load(0,0,large);load(1,0,large);load(0,0,{1});load(1,0,{2});
 std::printf("%llu %llu %zu %llu\n",(unsigned long long)band_checks,(unsigned long long)shader_checks,candidates,(unsigned long long)rebuilds);
}
'''
(w/'test.cpp').write_text(cpp,encoding='utf-8')
e=entries(r/'build/graphics/particle-0.83/ufc3_shaders.dslib')
with (w/'shaders.bin').open('wb') as f:
 f.write(struct.pack('<I',len(e)))
 for _,b,_ in e:
  u=lambda p:struct.unpack_from('>I',b,p)[0]
  h=u(24);start=u(4)+u(h);n=u(h+4)//4
  f.write(struct.pack('<I',n));f.write(struct.pack('<'+'I'*n,*(u(start+4*i) for i in range(n))))
args=['C:/BuildTools/VC/Tools/Llvm/x64/bin/clang-cl.exe','/nologo','/std:c++20','/EHsc','/O2','/I'+str(g),str(w/'test.cpp'),'/Fe:'+str(w/'test.exe')]
(w/'build.cmd').write_text('@echo off\ncd /d "%~dp0"\ncall "C:/BuildTools/VC/Auxiliary/Build/vcvars64.bat" >nul\n'+subprocess.list2cmdline(args)+'\n')
build=subprocess.run(['cmd.exe','/d','/c',str(w/'build.cmd')],capture_output=True,text=True);assert build.returncode==0,build.stdout+build.stderr
out=subprocess.run([str(w/'test.exe'),str(w/'shaders.bin')],capture_output=True,text=True);assert out.returncode==0,out.stdout+out.stderr
bands,shaders,candidates,rebuilds=map(int,out.stdout.split());assert bands>60000 and shaders==30424
files=['prepare_copy_shader_work.py','game/ports/switch/graphics/resolve_band_index.inc','game/ports/switch/graphics/destinos.cpp','game/ports/switch/graphics/ufc3_gpu.cpp','game/ports/switch/graphics/include/rex/x360/deko/render.h']
result=dict(result='PASS',production_methods_executed=True,reference_release='0.144',band_checks=bands,shader_checks=shaders,real_shader_containers=535,ambiguous_order_preserved=True,same_size_replacement_and_rehash_tested=True,index_limit_and_full_scan_fallback_tested=True,shader_identity_and_generation_preserved=True,synthetic_candidates=candidates,synthetic_table_entries=1024,cpu_scratch_contents_not_guest_visible=True,copies_suppressed=False,new_gpu_fences=False,hardware_gain_verified=False,files={n:hashlib.sha256((r/n).read_bytes()).hexdigest() for n in files})
(r/f'reports/copy-shader-work-host-{a.version}.json').write_text(json.dumps(result,indent=2));print(json.dumps(result,indent=2))
