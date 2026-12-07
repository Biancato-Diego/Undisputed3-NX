"""Replay the captured BC3/albedo-versus-old-RGBA8-address collision."""
from pathlib import Path
import subprocess,json,hashlib
root=Path(__file__).resolve().parent;work=root/'build/resolve-fetch-0138';work.mkdir(exist_ok=True)
source=(root/'game/ports/switch/graphics/destinos.cpp').read_text();a=source.index('const ImagenDk* RenderDk::TexturaResuelta(uint32_t direccion, uint32_t ancho');b=source.index('// ---- Copies',a);body=source[a:b]
assert 'f[1]&63)' in (root/'game/ports/switch/graphics/texturas.cpp').read_text()
cpp=work/'check.cpp';exe=work/'check.exe'
cpp.write_text(r'''
#include <cstdint>
#include <unordered_map>
#include <cstdio>
#include <cstdlib>
#include "resolve_lifetime.inc"
#include "resolve_fetch.inc"
enum {DkImageFormat_Z24S8=2};
struct ImagenDk {uint32_t ancho,alto,formato=0;};
struct R {ImagenDk imagen;bool escrita=true;uint32_t formato_guest=6;ufc3::gpu::resolve::Lifetime lifetime;};
struct RenderDk {
 std::unordered_map<uint32_t,R> resueltas_;std::unordered_map<uint64_t,R> resueltas_otras_;
 uint64_t fotograma_=20;unsigned lookups=0;
 const ImagenDk* TexturaResuelta(uint32_t a){++lookups;auto it=resueltas_.find(a);return it==resueltas_.end()?nullptr:&it->second.imagen;}
 const ImagenDk* TexturaResuelta(uint32_t,uint32_t,uint32_t,uint32_t);
};
''' + body + r'''
void check(bool b){if(!b)std::abort();}
int main(){
 RenderDk r;constexpr uint32_t base=0x1C89F000;
 r.resueltas_.emplace(base,R{{64,64},true,6});
 // Real captured female albedo: BC3 1024x1024. The old lookup selected this
 // unrelated 64x64 cube-face resolve; the fixed lookup must use guest BC3.
 check(r.TexturaResuelta(base)!=nullptr);r.lookups=0;
 check(r.TexturaResuelta(base,1024,1024,20)==nullptr && r.lookups==0);
 uint64_t cases=1;
 auto family=[](unsigned f){
   if(f==2||f==8)return 1u;if(f==3)return 2u;if(f==4)return 3u;if(f==15)return 4u;
   if(f==6||f==14||f==50)return 5u;if(f==7||f==54)return 6u;
   if(f==25)return 7u;if(f==26)return 8u;if(f==32)return 9u;
   if(f==22||f==23)return 10u;return 0u;
 };
 for(unsigned requested=0;requested<64;++requested)for(unsigned stored=0;stored<64;++stored){
   r.resueltas_.at(base).formato_guest=stored;
   const bool expected=family(requested)&&family(requested)==family(stored);
   check(bool(r.TexturaResuelta(base,64,64,requested))==expected);++cases;
 }
 r.resueltas_.at(base).formato_guest=6;
 r.resueltas_otras_.emplace((uint64_t(1)<<32)|base,R{{1024,1024},true,15});
 check(r.TexturaResuelta(base,1024,1024,20)==nullptr);
 check(r.TexturaResuelta(base,1024,1024,15)==&r.resueltas_otras_.begin()->second.imagen);cases+=2;
 // Preserve existing native540 canvas adaptation for compatible formats.
 r.resueltas_otras_.clear();r.resueltas_.at(base).imagen={960,540};
 check(r.TexturaResuelta(base,1280,720,6)==&r.resueltas_.at(base).imagen);++cases;
 std::printf("%llu\n",static_cast<unsigned long long>(cases));
}
''',encoding='utf-8')
cmd=['C:/BuildTools/VC/Tools/Llvm/x64/bin/clang-cl.exe','/nologo','/std:c++20','/O2','/EHsc','/I'+str(root/'game/ports/switch/graphics'),str(cpp),'/Fe:'+str(exe)]
batch=work/'build.cmd';batch.write_text('@echo off\ncd /d "%~dp0"\ncall "C:/BuildTools/VC/Auxiliary/Build/vcvars64.bat" >nul\n'+subprocess.list2cmdline(cmd)+'\n')
p=subprocess.run(['cmd.exe','/d','/c',str(batch)],capture_output=True,text=True);assert p.returncode==0,p.stdout+p.stderr
cases=int(subprocess.check_output([str(exe)],text=True));assert cases==4100,cases
result=dict(result='PASS',cases=cases,production_lookup_executed=True,captured_albedo_base='1C89F000',captured_albedo_format=20,captured_albedo_size=[1024,1024],stale_resolve_format=6,stale_resolve_size=[64,64],old_collision_reproduced=True,blocked_compressed_resolve_lookup=True,native_540_compatible_fallback_preserved=True,switch_skin_fix_verified=False,source_sha256=hashlib.sha256(body.encode()).hexdigest())
(root/'reports/resolve-fetch-host-0.150.json').write_text(json.dumps(result,indent=2));print(json.dumps(result,indent=2))
