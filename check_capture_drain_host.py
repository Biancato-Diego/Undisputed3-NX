"""Execute the production writer/drain method with controlled GPU fence boundaries."""
from pathlib import Path
import subprocess,json,hashlib
r=Path(__file__).resolve().parent;w=r/'build/capture-drain-0125';w.mkdir(exist_ok=True)
p=r/'game/ports/switch/graphics/destinos.cpp';s=p.read_text();a=s.index('void RenderDk::EscribirPasos()');b=s.index('\nvoid RenderDk::RestaurarEstencil',a);body=s[a:b]
cpp=r'''
#include "capture_file.inc"
#include <filesystem>
#include <vector>
#include <cstdio>
#include <cstdlib>
using DkMemBlock=void*;unsigned released=0,destroyed=0;
uint8_t rgba[288*160*4]={};
void dkMemBlockDestroy(DkMemBlock b){if(b!=rgba)std::abort();++released;}
void dkMemBlockFlushCpuCache(DkMemBlock,unsigned,unsigned){}
void*dkMemBlockGetCpuAddr(DkMemBlock b){return b;}
namespace rex::filesystem{auto GetExecutableFolder(){return std::filesystem::current_path();}}
namespace fmt{template<class...A>std::string format(const char*,A...){return "capture.ppm";}}
#define REXLOG_INFO(...) ((void)0)
#define REXLOG_ERROR(...) ((void)0)
struct Imagen{int id=1;};
struct Paso{uint64_t trabajo;unsigned offset=0,captura=1,numero=0,base=0,ancho=288,alto=160;Imagen imagen;};
using PasoVolcado=Paso;
struct Core{bool open=true,complete=false;bool TrabajoAbierto(){return open;}bool TrabajoTerminado(uint64_t job){return complete&&job<10;}};
struct RenderDk{Core nucleo_;uint64_t trabajo_=5;std::vector<Paso>pasos_;int volcando_captura_=0;unsigned pasos_usados_=1;DkMemBlock bloque_pasos_=rgba;
void DestruirImagen(Imagen&){++destroyed;}void EscribirPasos();};
namespace{constexpr unsigned kPasoAncho=288,kPasoAlto=160;}
'''+body+r'''
void check(bool b){if(!b)std::abort();}
int main(){std::filesystem::create_directories("capturas-0.125");unsigned cases=0;
 RenderDk d;d.pasos_.push_back({5});d.nucleo_.complete=true;d.EscribirPasos();check(d.pasos_.size()==1&&!released&&!destroyed);++cases;
 d.pasos_[0].trabajo=4;d.nucleo_.complete=false;d.EscribirPasos();check(d.pasos_.size()==1&&!released&&!destroyed);++cases;
 d.volcando_captura_=1;d.nucleo_.complete=true;d.EscribirPasos();check(d.pasos_.empty()&&!released&&destroyed==1&&d.bloque_pasos_);++cases;
 d.volcando_captura_=0;d.EscribirPasos();check(!d.bloque_pasos_&&released==1&&d.pasos_usados_==0);++cases;
 d.EscribirPasos();check(released==1);++cases;
 RenderDk mixed;mixed.pasos_={{4},{10}};mixed.nucleo_.complete=true;mixed.EscribirPasos();check(mixed.pasos_.size()==1&&released==1&&mixed.bloque_pasos_);++cases;
 mixed.pasos_[0].trabajo=3;mixed.EscribirPasos();check(mixed.pasos_.empty()&&released==2&&!mixed.bloque_pasos_);++cases;
 check(std::filesystem::file_size("capturas-0.125/capture.ppm")==288*160*3+15);++cases;
 printf("%u\n",cases);
}
'''
(w/'test.cpp').write_text(cpp)
args=['C:/BuildTools/VC/Tools/Llvm/x64/bin/clang-cl.exe','/nologo','/std:c++20','/EHsc','/O2','/I'+str(r/'game/ports/switch/graphics'),str(w/'test.cpp'),'/Fe:'+str(w/'test.exe')]
(w/'build.cmd').write_text('@echo off\ncd /d "%~dp0"\ncall "C:/BuildTools/VC/Auxiliary/Build/vcvars64.bat" >nul\n'+subprocess.list2cmdline(args)+'\n')
t=subprocess.run(['cmd.exe','/d','/c',str(w/'build.cmd')],capture_output=True,text=True);assert t.returncode==0,t.stdout+t.stderr
t=subprocess.run([str(w/'test.exe')],cwd=w,capture_output=True,text=True);assert t.returncode==0,t.stdout+t.stderr
assert 'if (!pasos_.empty() || (bloque_pasos_ && !volcando_captura_))' in s
d=dict(result='PASS',version='0.125',cases=int(t.stdout),production_drain_method_executed=True,active_capture_preserves_buffer=True,current_and_pending_gpu_work_preserve_buffer=True,completed_readbacks_written_before_release=True,no_double_release=True,subsequent_allocation_offsets_reset=True,staging_bytes=64*288*160*4,body_sha256=hashlib.sha256(body.encode()).hexdigest(),source_sha256=hashlib.sha256(p.read_bytes()).hexdigest(),hardware_gpu_lifetime_verified=False)
(r/'reports/capture-drain-host-0.125.json').write_text(json.dumps(d,indent=2));print(json.dumps(d,indent=2))
