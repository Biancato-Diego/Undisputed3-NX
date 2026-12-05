"""Run the production readback admission prefix; GPU copying remains device-only."""
from pathlib import Path
import json,hashlib,subprocess
r=Path(__file__).resolve().parent;w=r/'build/manual-readback-0128';w.mkdir(exist_ok=True)
s=(r/'game/ports/switch/graphics/destinos.cpp').read_text();a=s.index('void RenderDk::VolcarPaso(');a=s.index('{',a)+1;b=s.index('  constexpr uint32_t kBytes',a);prefix=s[a:b]
assert 'if (!capturas && !volcando_captura_)' in prefix and 'if (!final && !ufc3::gpu::capture::AllowStep' in prefix
def body(name,text):return 'bool '+name+'(const ImagenDk& origen,bool final=false){'+text.replace('return;','return false;')+'return true;}\n'
cpp=r'''
#include "render_capture.inc"
#include <cstdio>
#include <cstdlib>
int level=0;
#define REXCVAR_GET(...) level
struct ImagenDk{bool profundidad=false;unsigned ancho=64,alto=64;};
struct RenderDk{int volcando_captura_=0,pasos_usados_=0,pasos_captura_=0,pasos_juego_=0,pasos_menu_=0;unsigned dibujos_ultimo_fotograma_=1200;
static constexpr int kPasosMaximo=64;
'''+body('Manual',prefix)+body('Legacy',prefix)+body('Old',prefix.replace('if (!capturas && !volcando_captura_)','if (!capturas)'))+r'''
};
void check(bool b){if(!b)std::abort();}
int main(){unsigned cases=0;RenderDk g;ImagenDk small,large{false,1280,720};
 check(!g.Manual(small)&&!g.Manual(small,true));cases+=2;
 g.volcando_captura_=1;check(!g.Old(small));++cases;
 for(int frame=1;frame<=4;++frame){g.volcando_captura_=frame;
  for(auto image:{small,large})for(int i=0;i<20;++i){bool admitted=g.Manual(image);check(admitted==(i<7));if(admitted)++g.pasos_usados_;++cases;}
  check(g.Manual(large,true));++g.pasos_usados_;++cases;
 }
 check(g.pasos_usados_==60);++cases;
 g.pasos_usados_=64;check(!g.Manual(large,true));++cases;
 g.pasos_usados_=0;ImagenDk depth{true,1280,720};check(!g.Manual(depth,true));++cases;
 // Legacy automatic limit still applies when it is configured explicitly.
 level=2;RenderDk legacy;
 for(int frame=10;frame<=12;++frame){legacy.volcando_captura_=frame;check(legacy.Legacy(small)==(frame<12));++cases;}
 printf("%u\n",cases);
}
'''
(w/'test.cpp').write_text(cpp)
args=['C:/BuildTools/VC/Tools/Llvm/x64/bin/clang-cl.exe','/nologo','/std:c++20','/EHsc','/O2','/I'+str(r/'game/ports/switch/graphics'),str(w/'test.cpp'),'/Fe:'+str(w/'test.exe')]
(w/'build.cmd').write_text('@echo off\ncd /d "%~dp0"\ncall "C:/BuildTools/VC/Auxiliary/Build/vcvars64.bat" >nul\n'+subprocess.list2cmdline(args)+'\n')
p=subprocess.run(['cmd.exe','/d','/c',str(w/'build.cmd')],capture_output=True,text=True);assert p.returncode==0,p.stdout+p.stderr
p=subprocess.run([str(w/'test.exe')],capture_output=True,text=True);assert p.returncode==0,p.stdout+p.stderr
call='if(volcando_captura_ && fuente)VolcarPaso(*fuente,base,true);'
assert s.index(call)<s.index('CerrarTrabajo();  // submitted before returning',s.index(call))
d=dict(result='PASS',version='0.136',cases=int(p.stdout),production_admission_prefix_executed=True,old_manual_zero_readbacks_reproduced=True,manual_cvar_zero_enabled=True,inactive_capture_disabled=True,per_four_capture_readbacks=60,final_scene_slot_reserved=True,legacy_explicit_limit_preserved=True,depth_and_capacity_preserved=True,gpu_copy_hardware_verified=False,prefix_sha256=hashlib.sha256(prefix.encode()).hexdigest(),source_sha256=hashlib.sha256((r/'game/ports/switch/graphics/destinos.cpp').read_bytes()).hexdigest())
(r/'reports/manual-readback-host-0.136.json').write_text(json.dumps(d,indent=2));print(json.dumps(d,indent=2))
