"""Execute persistence, disabled capture scheduling and audio counters on host."""
from pathlib import Path
import subprocess,json,hashlib,argparse
parser=argparse.ArgumentParser();parser.add_argument("--version",default="0.113");version=parser.parse_args().version
root=Path(__file__).resolve().parent;w=root/'build/settings-host-0.112';w.mkdir(exist_ok=True)
cpp=r'''#include <cstdio>
#include <cstdlib>
#include "graphics/language_choice.inc"
#include "graphics/render_capture.inc"
#include "audio_delivery.inc"
void check(bool v){if(!v)std::abort();}
int main(){
 using namespace ufc3;language::preference_path="choice.cfg";std::remove(language::preference_path);
 check(language::Load()==9);check(language::Choose(1));check(language::active==9&&language::requested==1&&language::RestartNeeded());check(language::Load()==1&&language::English()&&!language::RestartNeeded());
 check(!language::Choose(4)&&language::requested==1);check(language::Choose(9));check(language::Load()==9);
 for(const char* bad:{"", "2\n", "1", "1\ntrailing", "9x"}){FILE*f=fopen("choice.cfg","wb");fputs(bad,f);fclose(f);check(language::Load()==9);}
 language::preference_path="missing-directory/choice.cfg";check(!language::Choose(1)&&language::requested==9&&language::save_failed);
 using namespace gpu;check(!capture::enabled);for(int i=0;i<1000;++i){capture::Arm();check(capture::Poll()==0&&!capture::armed&&capture::requested==0);}
 capture::enabled=true;capture::Arm();check(capture::Poll()==1&&capture::Poll()==0);
 for(unsigned i=2;i<=4;++i){capture::previous-=std::chrono::seconds(31);check(capture::Poll()==i);}capture::previous-=std::chrono::seconds(31);check(capture::Poll()==0);
 audio_delivery::Counters c;c.Begin(1000000000,8192);c.Finish(1000000000,1000000500);c.Begin(1021333333,8192);auto s=c.Take();check(s.callbacks==2&&s.late==0&&s.max_gap_ns==21333333&&s.max_work_ns==500);
 c.Begin(1060000000,8192);s=c.Take();check(s.callbacks==1&&s.late==1&&s.max_gap_ns==38666667&&s.max_work_ns==0);s=c.Take();check(s.callbacks==0&&s.late==0);
 int one=1,two=2;audio_delivery::Start(&one);audio_delivery::Start(&two);check(audio_delivery::owner==&one);{audio_delivery::Scope ignored(&two,8192);}check(audio_delivery::counters.Take().callbacks==0);{audio_delivery::Scope observed(&one,8192);}check(audio_delivery::counters.Take().callbacks==1);audio_delivery::Stop(&two);check(audio_delivery::owner==&one);audio_delivery::Stop(&one);check(audio_delivery::owner==nullptr);
 puts("persistence, 1000 disabled polls, four bounded captures and audio counter/lifecycle cases PASS");
}'''
(w/'test.cpp').write_text(cpp)
args=['C:/BuildTools/VC/Tools/Llvm/x64/bin/clang-cl.exe','/nologo','/std:c++20','/EHsc','/O2','/I'+str(root/'game/ports/switch'),str(w/'test.cpp'),'/Fe:'+str(w/'test.exe')]
(w/'build.cmd').write_text('@echo off\ncd /d "%~dp0"\ncall "C:/BuildTools/VC/Auxiliary/Build/vcvars64.bat" >nul\n'+subprocess.list2cmdline(args)+'\n')
p=subprocess.run(['cmd.exe','/d','/c',str(w/'build.cmd')],capture_output=True,text=True);assert p.returncode==0,p.stdout+p.stderr
print(subprocess.check_output([str(w/'test.exe')],cwd=w,text=True))
sources=['game/ports/switch/graphics/language_choice.inc','game/ports/switch/graphics/render_capture.inc','game/ports/switch/audio_delivery.inc']
r=dict(result='PASS',version=version+'.0',persistent_language_and_restart=True,corrupt_and_missing_file_fallback=True,failed_save_preserves_selection=True,disabled_capture_polls=1000,bounded_capture_frames=4,audio_callback_gap_and_work_counters=True,audio_owner_lifecycle=True,source_sha256={s:hashlib.sha256((root/s).read_bytes()).hexdigest() for s in sources},hardware_verified=False)
(root/('reports/runtime-settings-host-'+version+'.json')).write_text(json.dumps(r,indent=2))
