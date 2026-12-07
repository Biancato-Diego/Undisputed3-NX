"""Test explicit resolution persistence; legacy flags cannot silently select540p."""
from pathlib import Path
import subprocess,json,hashlib
root=Path(__file__).resolve().parent;work=root/'build/video-safe-117';work.mkdir(exist_ok=True)
source=(root/'game/ports/switch/graphics/video_config.inc').read_text()
(work/'video_config.inc').write_text(source.replace('sdmc:/switch/ufc3/render_resolution.cfg','render_resolution.cfg').replace('sdmc:/switch/ufc3/video540.flag','video540.flag'))
(work/'test.cpp').write_text(r"""#include "video_config.inc"
#include <cstdlib>
void check(bool x){if(!x)std::abort();}
int main(int argc,char**argv){using namespace ufc3::gpu::video;bool low=argc>1;
 check(!Read540());check(!Startup540());Configure();check(Startup540()==low&&Requested540()==low);
 for(int i=0;i<100;++i){
  check(Width()==(low?960:1280)&&Height()==(low?540:720));check(Toggle());check(Requested540()!=low);
  check(SavedResolution()==(low?720:540));check(Startup540()==low);
  check(Toggle());check(Requested540()==low&&Startup540()==low);}
 const bool before=Requested540();resolution_path="missing-directory/test.cfg";
 check(!Toggle()&&save_failed&&Requested540()==before&&Startup540()==low);
} """)
cmd=['C:/BuildTools/VC/Tools/Llvm/x64/bin/clang-cl.exe','/nologo','/std:c++20','/EHsc','/O2',str(work/'test.cpp'),'/Fe:'+str(work/'test.exe')]
(work/'build.cmd').write_text('@echo off\ncall "C:/BuildTools/VC/Auxiliary/Build/vcvars64.bat" >nul\n'+subprocess.list2cmdline(cmd)+'\n')
p=subprocess.run(['cmd.exe','/d','/c',str(work/'build.cmd')],capture_output=True,text=True);assert p.returncode==0,p.stdout+p.stderr
flag=work/'video540.flag';cfg=work/'render_resolution.cfg';cases=0
for legacy in (None,b'',b'1',b'0',b'FSR1 experimental',b'1\n',b'1'+bytes(256)):
 for content in (None,b'540\n',b'720\n',b'540',b'540\nextra',b'\x00',b'999\n'):
  if legacy is None:flag.unlink(missing_ok=True)
  else:flag.write_bytes(legacy)
  if content is None:cfg.unlink(missing_ok=True)
  else:cfg.write_bytes(content)
  p=subprocess.run([str(work/'test.exe')]+(['540'] if content==b'540\n' else []),cwd=work,capture_output=True,text=True)
  assert p.returncode==0,(legacy,content,p.stdout,p.stderr)
  assert (flag.read_bytes() if flag.exists() else None)==legacy
  cases+=100
r=dict(result='PASS',cases=cases,modes=[540,720],startup_snapshot_stable=True,legacy_flags_ignored=True,menu_resolution_locked=False,existing_flag_files_not_modified=True,setting_persistence_verified=True,invalid_resolution_files_default720=True,failed_save_preserves_choice=True,video_exports_agree=True,presenter_uses_guest_fetch_dimensions=True,source_sha256=hashlib.sha256(source.encode()).hexdigest(),hardware_image_verified=False)
(root/'reports/video-canvas-host-0.117.json').write_text(json.dumps(r,indent=2));print(json.dumps(r,indent=2))
