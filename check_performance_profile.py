from pathlib import Path
import subprocess,json,hashlib
root=Path.cwd();w=root/'build/profile-host-089';w.mkdir(exist_ok=True)
cpp='''#include <vector>
#include <cstdio>
#include <cstdlib>
#include "shader_state.inc"
#include "performance_profile.inc"
int main(){unsigned cases=0,missed=0;
 for(unsigned n=4;n<=2048;n+=127){std::vector<uint32_t>a(n);for(unsigned i=0;i<n;++i)a[i]=i*117+19;auto b=a;
 if(!ufc3::gpu::shader_state::Equal(a,b))return 1;++cases;
 for(unsigned i=0;i<n;++i){b=a;b[i]^=0x10000;if(ufc3::gpu::shader_state::Equal(a,b))return 2;
 missed+=(a.front()==b.front()&&a[n/2]==b[n/2]&&a.back()==b.back());++cases;}
 b.push_back(0);if(ufc3::gpu::shader_state::Equal(a,b))return 3;++cases;}

 printf("%u %u\\n",cases,missed);}
'''
(w/'test.cpp').write_text(cpp);args=['C:/BuildTools/VC/Tools/Llvm/x64/bin/clang-cl.exe','/nologo','/std:c++20','/EHsc','/O2','/I'+str(root/'game/ports/switch/graphics'),str(w/'test.cpp'),'/Fe:'+str(w/'test.exe')]
(w/'build.cmd').write_text('@echo off\ncd /d "%~dp0"\ncall "C:/BuildTools/VC/Auxiliary/Build/vcvars64.bat" >nul\n'+subprocess.list2cmdline(args)+'\n');p=subprocess.run(['cmd.exe','/d','/c',str(w/'build.cmd')],capture_output=True,text=True);assert p.returncode==0,p.stdout+p.stderr
cases,missed=map(int,subprocess.check_output([str(w/'test.exe')],text=True).split());r=dict(result='PASS',cases=cases,old_three_word_false_matches_reproduced=missed,audience_pairs=[[201,182],[201,428]],audience_selector_reviewed_against_captured_materials=True,shader_state_sha256=hashlib.sha256((root/'game/ports/switch/graphics/shader_state.inc').read_bytes()).hexdigest(),profile_sha256=hashlib.sha256((root/'game/ports/switch/graphics/performance_profile.inc').read_bytes()).hexdigest(),hardware_verified=False)
(root/'reports/performance-profile-0.89.json').write_text(json.dumps(r,indent=2));print(json.dumps(r))
