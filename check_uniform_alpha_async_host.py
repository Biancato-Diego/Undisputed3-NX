"""Execute the actual optional-shader selection and completion lambda."""
from pathlib import Path
import subprocess,json,hashlib
ROOT=Path(__file__).resolve().parent;WORK=ROOT/'build/uniform-alpha-async';WORK.mkdir(exist_ok=True)
s=(ROOT/'game/ports/switch/graphics/dibujos.cpp').read_text()
a=s.index('  const DkShader* fs=nullptr;');b=s.index('\n  if (!vs || !fs)',a);body=s[a:b]
cpp=r'''
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <map>
#include <mutex>
#include <memory>
#include <functional>
#include <string>
#include <vector>
#include <tuple>
#define REXCVAR_GET(x) (x)
bool deko_diagnostico_magenta=false;
uint64_t XXH3_64bits(const void* p,size_t n){auto b=(const uint8_t*)p;uint64_t h=1;for(size_t i=0;i<n;++i)h=h*131+b[i];return h;}
struct DkShader{unsigned id;};struct Entrada{std::vector<uint32_t>spirv{1};};
struct Info{uint64_t huella=0x1234;uint32_t mascara=0x70002;};
struct ClaveCargado{const Entrada*p;uint32_t s,v;bool operator<(const ClaveCargado&o)const{return std::tie(p,s,v)<std::tie(o.p,o.s,o.v);}};
namespace deko{
struct CacheDksh{struct Clave{uint64_t h;uint32_t s,v;bool operator<(const Clave&o)const{return std::tie(h,s,v)<std::tie(o.h,o.s,o.v);}};bool ready=false;const void*Buscar(Clave){return ready?this:nullptr;}};
struct Code{std::string glsl="correct shader";};bool code_valid=true;
Code SpirvAGlsl(const std::vector<uint32_t>&,uint32_t){return {code_valid?"correct shader":""};}
struct Compilador{struct Resultado{bool ok;std::vector<uint8_t>dksh;};};
}
struct Bandeja{std::mutex candado;std::vector<std::pair<deko::CacheDksh::Clave,std::vector<uint8_t>>>hechas;unsigned fallidas=0;};
struct Compiler{unsigned queued=0;std::function<void(deko::Compilador::Resultado)>callback;void Encolar(bool vertex,const std::string&s,std::function<void(deko::Compilador::Resultado)>f){if(vertex||s.empty())std::abort();++queued;callback=f;}};
unsigned checks=0;void check(bool x){++checks;if(!x){printf("failed %u\n",checks);std::abort();}}
struct Render{
 std::map<ClaveCargado,int>cargados_;deko::CacheDksh cache_;std::map<uint64_t,bool>en_fondo_;Compiler compilador_;
 std::shared_ptr<Bandeja>bandeja_=std::make_shared<Bandeja>();
 uint64_t uniform_alpha_draws_=0,uniform_alpha_pending_=0;bool fs_vacio_valido_=true,bad_opaque=false;
 DkShader base{1},opaque{2},fs_vacio_{3};unsigned base_calls=0,opaque_calls=0;Info info;
 const Info&InfoDe(const Entrada&){return info;}
 const DkShader*ShaderDe(const Entrada&,uint32_t s,uint32_t,uint32_t){if(s&2){++base_calls;return &base;}++opaque_calls;return bad_opaque?nullptr:&opaque;}
 const DkShader*Select(const Entrada*ps,uint32_t especializacion,uint32_t especializacion_ps,uint32_t variante_ps){
'''+body+r'''
 return fs;
 }
};
int main(){Entrada material;
 for(bool magenta:{false,true})for(unsigned variant:{0u,1u})for(bool candidate:{false,true})for(bool loaded:{false,true})for(bool cached:{false,true}){
  Render r;deko_diagnostico_magenta=magenta;r.cache_.ready=cached;
  if(loaded)r.cargados_[{&material,0,0}]=1;
  bool active=candidate&&!magenta&&!variant&&(loaded||cached);
  bool enqueue=candidate&&!magenta&&!variant&&!loaded&&!cached;
  for(unsigned i=0;i<100;++i){auto p=r.Select(&material,0x40002,candidate?0:0x40002,variant);check(p->id==(active?2u:1u));}
  check(r.compilador_.queued==unsigned(enqueue));check(r.uniform_alpha_draws_==(active?100:0));check(r.uniform_alpha_pending_==(enqueue?100:0));
  if(enqueue){
   r.compilador_.callback({true,{1,2,3}});check(r.bandeja_->hechas.size()==1&&!r.bandeja_->fallidas);
   auto k=r.bandeja_->hechas[0].first;check(k.h==0x1234&&k.s==0&&k.v==0);
   r.cache_.ready=true;check(r.Select(&material,0x40002,0,0)->id==2);
  }
 }
 deko_diagnostico_magenta=false;
 {Render r;r.Select(&material,0x40002,0,0);r.compilador_.callback({false,{}});check(r.bandeja_->fallidas==1&&r.bandeja_->hechas.empty());check(r.Select(&material,0x40002,0,0)->id==1&&r.compilador_.queued==1);}
 {Render r;r.cache_.ready=true;r.bad_opaque=true;check(r.Select(&material,0x40002,0,0)->id==1&&!r.uniform_alpha_draws_);}
 {Render r;check(r.Select(nullptr,0x40002,0,0)->id==3&&!r.compilador_.queued);}
 {Render r;r.Select(&material,0x40002,0,0);auto callback=r.compilador_.callback;r.bandeja_.reset();callback({true,{1}});check(true);}
 {Render r;deko::code_valid=false;check(r.Select(&material,0x40002,0,0)->id==1&&!r.compilador_.queued);deko::code_valid=true;}
 printf("%u\n",checks);
}
'''
(WORK/'test.cpp').write_text(cpp)
args=['C:/BuildTools/VC/Tools/Llvm/x64/bin/clang-cl.exe','/nologo','/std:c++20','/O2','/EHsc',str(WORK/'test.cpp'),'/Fe:'+str(WORK/'test.exe')]
(WORK/'build.cmd').write_text('@echo off\ncd /d "%~dp0"\ncall "C:/BuildTools/VC/Auxiliary/Build/vcvars64.bat" >nul\n'+subprocess.list2cmdline(args)+'\n')
p=subprocess.run(['cmd.exe','/d','/c',str(WORK/'build.cmd')],capture_output=True,text=True);assert p.returncode==0,p.stdout+p.stderr
p=subprocess.run([str(WORK/'test.exe')],capture_output=True,text=True);assert p.returncode==0,p.stdout+p.stderr
report=dict(result='PASS',checks=int(p.stdout),production_selection_and_callback_executed=True,original_while_pending_or_failed=True,enqueue_once=True,weak_lifetime_guard=True,magenta_and_other_variants_preserved=True,source_sha256=hashlib.sha256(body.encode()).hexdigest(),switch_performance_verified=False)
(ROOT/'reports/uniform-alpha-async-host-0.150.json').write_text(json.dumps(report,indent=2));print(json.dumps(report,indent=2))
