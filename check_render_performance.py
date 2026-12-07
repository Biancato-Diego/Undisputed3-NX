"""Execute the exact old/new resolve-cache routines and profiler guards on host."""
from pathlib import Path
import subprocess,hashlib,json
root=Path(__file__).resolve().parent;work=root/'build/render-performance-0.80';work.mkdir(exist_ok=True);gpu=root/'game/ports/switch/graphics'
current=(gpu/'destinos.cpp').read_text();previous=(root/'build/startup-symbols-0.79/destinos.cpp').read_text()
def method(s):
 a=s.index('RenderDk::Resuelta* RenderDk::ObtenerResuelta(');b=s.index('\nconst ImagenDk* RenderDk::TexturaResuelta',a)
 return s[a:b]
def guard(s):
 a=s.index('void RenderDk::PerfilAlCambiarDeFotograma() {')+len('void RenderDk::PerfilAlCambiarDeFotograma() {')
 b=s.index('  if (perfilando_) {',a);return s[a:b]
common='''#include <cstdint>
#include <unordered_map>
#include <algorithm>
#include <utility>
#include <cstdio>
#include <cstdlib>
#include <map>
#include <tuple>
#include "resolve_cache.inc"
#include "resolve_lifetime.inc"
#include "resolve_band_index.inc"
enum DkImageFormat{DkImageFormat_RGBA8_Unorm=12,DkImageFormat_R8_Unorm=1,DkImageFormat_RG16_Unorm=38,DkImageFormat_RGBA16_Float=53,DkImageFormat_Z24S8=42};
enum {DkImageType_2D=1,DkImageFlags_UsageRender=1,DkImageFlags_Usage2DEngine=2,DkImageFlags_HwCompression=4};
#define REXCVAR_GET(x) true
#define REXLOG_INFO(...) ((void)0)
struct Base {
 struct Image{uint32_t ancho=0,alto=0;DkImageFormat formato{};bool intercambio_rb=false,viva=false;unsigned serie=0,content=0;bool profundidad=false;};
 struct Resuelta{ufc3::gpu::resolve::Lifetime lifetime;Image imagen;uint32_t formato_guest=0;bool escrita=false;};
 ufc3::gpu::resolve::BandIndex<Resuelta> band_index_;
 std::unordered_map<uint32_t,Resuelta> resueltas_;std::unordered_map<uint64_t,Resuelta> resueltas_otras_;
 struct {bool pendiente=false;Resuelta* resuelta=nullptr;} frontal_;
 unsigned created=0,destroyed=0,generacion_texturas_=1;uint64_t fotograma_=0;
 static uint64_t ClaveOtra(uint32_t base,uint32_t w,uint32_t h,bool depth){return uint64_t(base)|(uint64_t(w&0x3FFF)<<32)|(uint64_t(h&0x3FFF)<<46)|(uint64_t(depth)<<60);}
 bool Rechazar(unsigned,const char*){return false;}
 bool CopiaFlotante(uint32_t f){return f==36;}
 void SombraMinimoResueltaEscrita(uint32_t){}
 void DestruirImagen(Image& im){++destroyed;im.viva=false;}
 bool CrearImagen(Image& im,int,DkImageFormat f,uint32_t w,uint32_t h,int,int,uint32_t,const char*){
  im={w,h,f,false,true,++created,0};return true;
 }
};
'''
cpp=common
for name,body in [('Legacy',method(previous)),('Current',method(current))]:
 cpp+='struct '+name+':Base{Resuelta* ObtenerResuelta(uint32_t,uint32_t,uint32_t,uint32_t,bool,bool);};\n'
 cpp+=body.replace('RenderDk',name)+'\n'
cpp+='\n#undef REXCVAR_GET\n#define REXCVAR_GET(x) interval\n'
for name,body in [('old_guard',guard(previous)),('new_guard',guard(current))]:
 cpp+='void '+name+'(void* perfil_bloque_,int interval,bool& perfilando_,unsigned& passes){'+body+'++passes;}\n'
cpp+='''int main(){
 Legacy old;Current now;unsigned tests=0;
 for(unsigned i=0;i<2000;++i){unsigned f=i%2?2:6;old.ObtenerResuelta(0x1F500000,512,512,f,false,false);now.ObtenerResuelta(0x1F500000,512,512,f,false,false);}
 if(old.created!=2000||now.created!=2||now.destroyed!=0)std::abort();
 // Cycle every supported host format and different dimensions at one address.
 Current mixed;std::map<std::tuple<unsigned,unsigned,unsigned,bool>,unsigned> ids;
 for(unsigned i=0;i<2000;++i)for(unsigned w:{1u,7u,32u,127u,128u,512u})for(unsigned f:{6u,2u,25u,36u,22u}){
  bool depth=f==22; if(!mixed.band_index_.Prepare(mixed.resueltas_))std::abort();auto* r=mixed.ObtenerResuelta(0x1F500000,w,w,f,false,depth);
  if(!mixed.band_index_.Prepare(mixed.resueltas_))std::abort();
  const auto& candidates=mixed.band_index_.Candidates(w,r->imagen.profundidad);
  if(candidates.size()!=1||candidates[0].second!=r)std::abort();
  auto key=std::make_tuple(w,w,f,depth);auto it=ids.find(key);
  if(it==ids.end()){ids[key]=r->imagen.serie;r->imagen.content=r->imagen.serie*13;r->escrita=true;}
  else if(it->second!=r->imagen.serie||r->imagen.content!=r->imagen.serie*13||!r->escrita)std::abort();
  ++tests;
 }
 if(mixed.created!=30||mixed.destroyed)std::abort();
 // TexturaResuelta identifies addresses by the low32 key bits.
 for(unsigned kind=0;kind<5;++kind)for(unsigned w:{1u,7u,32u,127u,128u,512u})
  if(uint32_t(ufc3::gpu::resolve::Key(0x1F500000,w,w,kind,false))!=0x1F500000)std::abort();
 unsigned old_profiles=0,new_profiles=0;bool old_active=false,new_active=false;
 for(unsigned i=0;i<2000;++i){old_guard((void*)1,0,old_active,old_profiles);new_guard((void*)1,0,new_active,new_profiles);}
 if(old_profiles!=2000||new_profiles||new_active)std::abort();
 unsigned guards=0;
 for(int interval=-2;interval<=20;++interval)for(unsigned buffer=0;buffer<2;++buffer)for(unsigned active=0;active<2;++active){
  unsigned passes=0;bool a=active;new_guard(buffer?(void*)1:nullptr,interval,a,passes);
  bool enabled=buffer&&interval>0;if((passes==1)!=enabled||(!enabled&&a))std::abort();++guards;
 }
 std::printf("%u %u %u %u %u %u\\n",tests,guards,old.created,now.created,old_profiles,new_profiles);
}'''
(work/'check.cpp').write_text(cpp)
args=['C:/BuildTools/VC/Tools/Llvm/x64/bin/clang-cl.exe','/nologo','/std:c++20','/EHsc','/O2','/I'+str(gpu),str(work/'check.cpp'),'/Fe:'+str(work/'check.exe')]
(work/'build.cmd').write_text('@echo off\ncd /d "%~dp0"\ncall "C:/BuildTools/VC/Auxiliary/Build/vcvars64.bat" >nul\n'+subprocess.list2cmdline(args)+'\n')
p=subprocess.run(['cmd.exe','/d','/c',str(work/'build.cmd')],capture_output=True,text=True);assert p.returncode==0,p.stdout+p.stderr
p=subprocess.run([str(work/'check.exe')],capture_output=True,text=True);assert p.returncode==0,p.stdout+p.stderr
cycles,guards,old_images,new_images,old_profiles,new_profiles=map(int,p.stdout.split())
report=dict(result='PASS',production_cache_method_used=True,production_band_index_invalidation_executed=True,production_profiler_guard_used=True,
 cache_cycles=cycles,profile_guard_cases=guards,old_images_created=old_images,new_images_created=new_images,
 old_disabled_interval_profile_passes=old_profiles,new_disabled_interval_profile_passes=new_profiles,
 thirty_format_size_combinations_preserve_image_identity_and_content=True,alternate_sampler_address_low32_abi_preserved=True,
 cache_method_sha256=hashlib.sha256(method(current).encode()).hexdigest(),profiler_guard_sha256=hashlib.sha256(guard(current).encode()).hexdigest(),
 helper_sha256=hashlib.sha256((gpu/'resolve_cache.inc').read_bytes()).hexdigest(),actual_switch_performance_measured=False)
(root/'reports/render-performance-host-candidate.json').write_text(json.dumps(report,indent=2));print(json.dumps(report,indent=2))
