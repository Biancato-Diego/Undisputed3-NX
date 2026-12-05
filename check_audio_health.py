from pathlib import Path
import hashlib,json,subprocess
root=Path(__file__).resolve().parent;work=root/'build/audio-health-0.73';work.mkdir(exist_ok=True)
source=root/'game/ports/switch/audio_health.inc';cpp=work/'check.cpp';exe=work/'check.exe'
body=source.read_text().replace('#include <switch.h>','')
cpp.write_text('''#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <thread>
static uint64_t tick=1;
uint64_t armGetSystemTick(){return tick;}
uint64_t armNsToTicks(uint64_t ns){return ns;}
uint64_t armTicksToNs(uint64_t t){return t;}
static unsigned logs=0;
#define REXLOG_WARN(...) (++logs)
''' + body + '''
unsigned cases=0;
void check(bool x){++cases;if(!x)std::abort();}
int main(){
 Ufc3AudioObserveImport("ignored",1,2,3);check(audio_last_lr.load()==0);
 Ufc3ReportAudioHealth();check(logs==0);
 Ufc3AudioCallbackState(true);check(audio_begins.load()==1 && audio_ends.load()==0);
 std::thread other([]{Ufc3AudioObserveImport("ignored",9,9,9);});other.join();check(audio_last_lr.load()==0);
 Ufc3AudioObserveImport("KeWaitForSingleObject",0x1234,0x4567,0x789A);
 check(audio_last_lr.load()==0x1234 && audio_last_r3.load()==0x4567 && audio_last_r4.load()==0x789A);
 Ufc3AudioSubmitted();check(audio_submit_tick.load()==tick);
 tick+=1000000000ull;Ufc3ReportAudioHealth();check(logs==0);
 tick+=10000000000ull;Ufc3ReportAudioHealth();check(logs==1);
 Ufc3ReportAudioHealth();check(logs==1);
 Ufc3AudioCallbackState(false);check(audio_ends.load()==1 && !observing_audio_callback);
 Ufc3AudioObserveImport("ignored",9,9,9);check(audio_last_lr.load()==0x1234);
 Ufc3AudioSubmitted();tick+=10000000000ull;Ufc3ReportAudioHealth();check(logs==2);
 std::printf("%u\\n",cases);
}
''',encoding='utf-8')
cmd=['C:/BuildTools/VC/Tools/Llvm/x64/bin/clang-cl.exe','/nologo','/std:c++20','/O2','/EHsc',str(cpp),'/Fe:'+str(exe)]
batch=work/'build.cmd';batch.write_text('@echo off\ncd /d "%~dp0"\ncall "C:/BuildTools/VC/Auxiliary/Build/vcvars64.bat" >nul\n'+subprocess.list2cmdline(cmd)+'\n')
p=subprocess.run(['cmd.exe','/d','/c',str(batch)],capture_output=True,text=True);assert not p.returncode,p.stdout+p.stderr
cases=int(subprocess.check_output([str(exe)],text=True).strip());assert cases==12
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
report=dict(result='PASS',version='0.73.0',cases=cases,source_sha256=sha(source),harness_sha256=sha(cpp),
 executable_sha256=sha(exe),scope='Production observation counters and per-thread import filter with modeled clock/logger; does not test audio recovery')
(root/'reports/audio-health-host-verification-0.73.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
print(json.dumps(report,indent=2))
