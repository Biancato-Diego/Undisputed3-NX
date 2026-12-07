"""Execute production packed-resolve retirement and test version/fence guards."""
from pathlib import Path
import subprocess,json,hashlib
root=Path(__file__).resolve().parent;work=root/'build/resolve-lifetime-0138';work.mkdir(exist_ok=True)
source=(root/'game/ports/switch/graphics/destinos.cpp').read_text()
a=source.index('void RenderDk::SoltarResueltasReflejadas() {');b=source.index('// ---- Real 4x MSAA',a);body=source[a:b]
assert source.index('  EscribirLecturasTerminadas();')<source.index('  SoltarResueltasReflejadas();')
assert 'r.lifetime.Readback(imagen.version,trabajo_);' in source
assert 'EsperarGpu' not in body and 'EsperarTrabajo' not in body
cpp=work/'check.cpp';exe=work/'check.exe'
cpp.write_text(r'''
#include <cstdint>
#include <unordered_map>
#include <cstdio>
#include <cstdlib>
#define REXLOG_INFO(...) ((void)0)
#include "resolve_lifetime.inc"
#include "resolve_band_index.inc"
struct Image { uint32_t ancho=32;bool profundidad=false; struct { uint32_t bytes=0; } memoria; uint64_t version=1; bool contenido_invalido=false;uint32_t resuelta_base=0; };
struct R {ufc3::gpu::resolve::Lifetime lifetime;Image imagen;uint32_t formato_guest=15;};
struct T {uint64_t fotograma=12,siguiente=100,intervalo=39;bool muestra_valida=true;};
struct RenderDk {
 ufc3::gpu::resolve::BandIndex<R> band_index_;
 std::unordered_map<uint32_t,R> resueltas_;std::unordered_map<uint64_t,R> resueltas_otras_;
 std::unordered_map<uint64_t,Image> destinos_;std::unordered_map<uint64_t,T> texturas_;
 struct {bool pendiente=false;R* resuelta=nullptr;} frontal_;
 struct {uint64_t done=1;bool TrabajoTerminado(uint64_t w){return w<=done;}} nucleo_;
 struct {unsigned clears=0;void Clear(){++clears;}} texture_bindings_;
 uint64_t fotograma_=122,generacion_texturas_=0,deferred_bytes=0;
 void DestruirImagen(Image& i){deferred_bytes+=i.memoria.bytes;i={};}
 void SoltarResueltasReflejadas();
};
''' + body + r'''
void check(bool b){if(!b)std::abort();}
int main(){
 uint64_t cases=0;
 for(unsigned fmt:{6u,15u,20u})for(unsigned version=0;version<6;++version)
 for(unsigned mirrored=0;mirrored<6;++mirrored)for(unsigned age:{0u,1u,120u,121u,500u})
 for(bool done:{false,true})for(bool pin:{false,true}){
   ufc3::gpu::resolve::Lifetime l;l.used_frame=10;l.mirrored_version=mirrored;l.mirrored_work=1;
   const bool expected=fmt==15&&version&&version==mirrored&&age>120&&done&&!pin;
   check(l.Retirable(fmt,version,10+age,done,pin)==expected);++cases;
 }
 for(unsigned missing=0;missing<20;++missing){
   ufc3::gpu::resolve::Lifetime l;
   for(unsigned version=1;version<20;++version){if(version!=missing)l.Readback(version,version);}
   check(l.mirrored_version==(missing?missing-1:19));++cases;
 }
 // Real production GC, both maps, busy work, recent use, missing write and a
 // render target still depending on a resolve. Destruction is deferred only.
 RenderDk r;
 for(unsigned n=0;n<160;++n){R v;v.imagen.memoria.bytes=2<<20;v.lifetime.Readback(1,1);
   if(n<80)r.resueltas_.emplace(n,v);else r.resueltas_otras_.emplace(n,v);
 }
 r.resueltas_[0].lifetime.mirrored_version=0;
 r.resueltas_[1].lifetime.used_frame=120;
 r.resueltas_[2].lifetime.mirrored_work=5;
 r.frontal_={true,&r.resueltas_[3]};
 r.destinos_[1].contenido_invalido=true;r.destinos_[1].resuelta_base=4;
 r.texturas_.emplace(1,T{});check(r.band_index_.Prepare(r.resueltas_));r.SoltarResueltasReflejadas();
 check(r.band_index_.Prepare(r.resueltas_));check(r.band_index_.Candidates(32,false).size()==r.resueltas_.size());
 for(const auto& [base,ptr]:r.band_index_.Candidates(32,false))check(ptr==&r.resueltas_.at(base));
 check(r.resueltas_.count(0)&&r.resueltas_.count(1)&&r.resueltas_.count(2)&&r.resueltas_.count(3)&&r.resueltas_.count(4));
 check(r.resueltas_.size()+r.resueltas_otras_.size()==64);
 check(r.deferred_bytes==(192ull<<20)&&r.generacion_texturas_==1&&r.texture_bindings_.clears==1);
 const auto& t=r.texturas_.at(1);check(t.fotograma==UINT64_MAX&&!t.siguiente&&t.intervalo==1&&!t.muestra_valida);++cases;
 // A completely non-mirrored workload must never be discarded for a budget.
 RenderDk blocked;
 for(unsigned n=0;n<160;++n){R v;v.imagen.memoria.bytes=2<<20;blocked.resueltas_.emplace(n,v);}
 blocked.SoltarResueltasReflejadas();check(blocked.resueltas_.size()==160&&!blocked.deferred_bytes);++cases;
 std::printf("%llu\n",static_cast<unsigned long long>(cases));
}
''',encoding='utf-8')
cmd=['C:/BuildTools/VC/Tools/Llvm/x64/bin/clang-cl.exe','/nologo','/std:c++20','/O2','/EHsc','/I'+str(root/'game/ports/switch/graphics'),str(cpp),'/Fe:'+str(exe)]
batch=work/'build.cmd';batch.write_text('@echo off\ncd /d "%~dp0"\ncall "C:/BuildTools/VC/Auxiliary/Build/vcvars64.bat" >nul\n'+subprocess.list2cmdline(cmd)+'\n')
p=subprocess.run(['cmd.exe','/d','/c',str(batch)],capture_output=True,text=True);assert p.returncode==0,p.stdout+p.stderr
cases=int(subprocess.check_output([str(exe)],text=True));assert cases==2182,cases
result=dict(result='PASS',cases=cases,production_gc_executed=True,band_index_invalidated_after_gc=True,missing_readback_retained=True,in_flight_retained=True,recent_and_pinned_retained=True,guest_texture_recheck_forced=True,free_uses_existing_slot_fence=True,hardware_second_fight_verified=False,source_sha256=hashlib.sha256(body.encode()).hexdigest())
(root/'reports/resolve-lifetime-host-0.150.json').write_text(json.dumps(result,indent=2));print(json.dumps(result,indent=2))
