"""Execute the production warmup gate; avoid profiling presentations/menu frames."""
from pathlib import Path
import argparse,subprocess,json,hashlib
p=argparse.ArgumentParser();p.add_argument('--version',default='0.144');version=p.parse_args().version
r=Path(__file__).resolve().parent;w=r/'build/cpu-combat-gate-host';w.mkdir(exist_ok=True)
text=(r/'game/ports/switch/graphics/destinos.cpp').read_text()
a=text.index('  // Wait for six consecutive combat-like');b=text.index('  const deko::EstadisticasNucleo n',a);body=text[a:b]
cpp='''#include <atomic>
#include <algorithm>
#include <cstdio>
#include <cstdlib>
namespace ufc3::gpu::overlay {inline std::atomic<unsigned> active_fps_target{30};}
unsigned requests=0,checks=0;
void Ufc3RequestFightSample(){++requests;}
void check(bool x){++checks;if(!x)std::abort();}
void interval(double dibujos,double fotogramas){
'''+body+'''}
int main(){
 for(unsigned i=0;i<100;++i)interval(12000,10);check(requests==0);
 ufc3::gpu::overlay::active_fps_target=60;
 for(unsigned i=0;i<100;++i)interval(7900,10);check(requests==0);
 for(unsigned i=0;i<5;++i){interval(11000,10);check(requests==0);}
 interval(11000,10);check(requests==1);
 ufc3::gpu::overlay::active_fps_target=30;interval(11000,10);
 ufc3::gpu::overlay::active_fps_target=60;
 for(unsigned i=0;i<5;++i){interval(11000,10);check(requests==1);}
 interval(0,10);
 for(unsigned i=0;i<5;++i){interval(11000,10);check(requests==1);}
 interval(11000,10);check(requests==2);
 printf("%u",checks);
}
'''
(w/'test.cpp').write_text(cpp)
args=['C:/BuildTools/VC/Tools/Llvm/x64/bin/clang-cl.exe','/nologo','/std:c++20','/EHsc','/O2','test.cpp','/Fe:test.exe']
cmd=w/'build.cmd';cmd.write_text('@echo off\ncd /d "%~dp0"\ncall "C:/BuildTools/VC/Auxiliary/Build/vcvars64.bat" >nul\n'+subprocess.list2cmdline(args)+'\n')
proc=subprocess.run(['cmd.exe','/d','/c',str(cmd)],capture_output=True,text=True);assert proc.returncode==0,proc.stdout+proc.stderr
proc=subprocess.run([str(w/'test.exe')],capture_output=True,text=True);assert proc.returncode==0,proc.stdout+proc.stderr
cpu=(r/'game/ports/switch/cpu_sampling_switch.inc').read_text();assert 'std::remove("sdmc:/switch/ufc3/cpu_profile.flag")' in cpu
report=dict(result='PASS',version=version+'.0',checks=int(proc.stdout),production_gate_executed=True,six_consecutive_combat_windows=True,presentation_30fps_rejected=True,small_draw_windows_rejected=True,transition_resets_gate=True,one_shot_flag_consumption_present=True,gate_sha256=hashlib.sha256(body.encode()).hexdigest(),cpu_source_sha256=hashlib.sha256((r/'game/ports/switch/cpu_sampling_switch.inc').read_bytes()).hexdigest(),hardware_capture_pending=True)
(r/f'reports/cpu-combat-gate-host-{version}.json').write_text(json.dumps(report,indent=2));print(json.dumps(report,indent=2))
