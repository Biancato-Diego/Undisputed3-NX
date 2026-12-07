from pathlib import Path
import subprocess,json
root=Path(__file__).resolve().parent;work=root/'build/video-canvas-093';work.mkdir(exist_ok=True)
production=(root/'game/ports/switch/graphics/video_config.inc').read_text()
# Only redirect SD storage to a local fixture. Exercise the unchanged production functions.
(work/'video_config.inc').write_text(production.replace('sdmc:/switch/ufc3/video540.flag','video540.flag'))
(work/'test.cpp').write_text('''#include <cstdlib>
#include "video_config.inc"
using namespace ufc3::gpu::video;
void check(bool b){if(!b)std::abort();}
int main(int argc,char**argv){
 bool low=argc>1;check(Startup540()==low);check(Width()==(low?960:1280));check(Height()==(low?540:720));
 check(Requested540()==low);check(Toggle());check(Requested540()!=low);check(Read540()!=low);
 check(Startup540()==low);check(Width()==(low?960:1280));check(Height()==(low?540:720));
 check(Toggle());check(Requested540()==low);check(Read540()==low);
}
''')
args=['C:/BuildTools/VC/Tools/Llvm/x64/bin/clang-cl.exe','/nologo','/std:c++20','/EHsc','/O2',str(work/'test.cpp'),'/Fe:'+str(work/'test.exe')]
(work/'build.cmd').write_text('@echo off\ncd /d "%~dp0"\ncall "C:/BuildTools/VC/Auxiliary/Build/vcvars64.bat" >nul\n'+subprocess.list2cmdline(args)+'\n')
p=subprocess.run(['cmd.exe','/d','/c',str(work/'build.cmd')],capture_output=True,text=True);assert p.returncode==0,p.stdout+p.stderr
flag=work/'video540.flag';flag.unlink(missing_ok=True)
subprocess.run([str(work/'test.exe')],cwd=work,check=True)
flag.write_text('legacy experimental flag');subprocess.run([str(work/'test.exe')],cwd=work,check=True)
flag.write_text('1');subprocess.run([str(work/'test.exe'),'540'],cwd=work,check=True);flag.unlink()
for name in ['game/ports/switch/video_mode_switch.cpp','game/ports/switch/graphics/xboxkrnl_video_native.cpp']:
 t=(root/name).read_text();assert 'video::Width()' in t and 'video::Height()' in t
assert 'video_mode->is_hi_def = 1;' in (root/'game/ports/switch/graphics/xboxkrnl_video_native.cpp').read_text()
assert 'flags |= mode.is_hi_def ? 2 : 0;' in (root/'game/ports/switch/graphics/xboxkrnl_video_native.cpp').read_text()
gpu=(root/'game/ports/switch/graphics/ufc3_gpu.cpp').read_text();assert 'swap,visible_w,visible_h' in gpu
r=dict(result='PASS',modes=[540,720],startup_snapshot_stable=True,setting_persistence_verified=True,video_exports_agree=True,presenter_uses_guest_fetch_dimensions=True,actual_game_resolution_hardware_verified=False)
(root/'reports/video-canvas-host-0.93.json').write_text(json.dumps(r,indent=2));print(json.dumps(r,indent=2))
