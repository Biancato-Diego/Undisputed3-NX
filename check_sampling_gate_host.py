from pathlib import Path
import subprocess,json,hashlib,argparse
parser=argparse.ArgumentParser();parser.add_argument("--version",default="0.114");version=parser.parse_args().version
root=Path(__file__).resolve().parent;w=root/'build/sampling-gate-host';w.mkdir(exist_ok=True)
src=(root/'game/ports/switch/cpu_sampling_switch.inc').read_text();enabled=src[src.index('inline bool Enabled()'):src.index('inline ::Thread worker')].replace('sdmc:/switch/ufc3/cpu_profile.flag','cpu_profile.flag')
request=src[src.index('extern "C" void Ufc3RequestFightSample()'):]
prefix=r'''#include <cstdio>
#include <cstdlib>
#include <atomic>
using Result=int;struct Thread{int handle=0;};
#define R_SUCCEEDED(x) ((x)==0)
#define R_FAILED(x) ((x)!=0)
#define REXLOG_INFO(...) ((void)0)
#define REXLOG_WARN(...) ((void)0)
int creates=0,starts=0;int waitSingleHandle(int,int){return 1;}void threadClose(Thread*){}
int threadCreate(Thread*,void(*)(void*),void*,void*,int,int,int){++creates;return 0;}int threadStart(Thread*){++starts;return 0;}
namespace ufc3::cpu_sampling {
'''
cpp=prefix+enabled+'''inline Thread worker;inline std::atomic<unsigned> state{0};inline void Run(void*){}
}
'''+request+r'''
int main(int argc,char**argv){bool on=argc>1&&argv[1][0]=='1';std::remove("cpu_profile.flag");if(on){FILE*f=fopen("cpu_profile.flag","wb");if(!f)std::abort();fclose(f);}
 for(int i=0;i<1000;++i)Ufc3RequestFightSample();if(creates!=int(on)||starts!=int(on))std::abort();puts("PASS");std::remove("cpu_profile.flag");}
'''
(w/'test.cpp').write_text(cpp);args=['C:/BuildTools/VC/Tools/Llvm/x64/bin/clang-cl.exe','/nologo','/std:c++20','/EHsc','/O2','test.cpp','/Fe:test.exe'];cmd=w/'build.cmd';cmd.write_text('@echo off\ncd /d "%~dp0"\ncall "C:/BuildTools/VC/Auxiliary/Build/vcvars64.bat" >nul\n'+subprocess.list2cmdline(args)+'\n');p=subprocess.run(['cmd.exe','/d','/c',str(cmd)],capture_output=True,text=True);assert p.returncode==0,p.stdout+p.stderr
for mode in ['0','1']:assert subprocess.check_output([str(w/'test.exe'),mode],cwd=w,text=True).strip()=='PASS'
r=dict(result='PASS',version=version+'.0',requests_per_mode=1000,no_worker_without_flag=True,single_worker_with_flag=True,production_enable_gate_and_request_executed=True,native_thread_services_modeled=True,source_sha256=hashlib.sha256((root/'game/ports/switch/cpu_sampling_switch.inc').read_bytes()).hexdigest())
(root/('reports/sampling-gate-host-'+version+'.json')).write_text(json.dumps(r,indent=2));print(json.dumps(r,indent=2))
