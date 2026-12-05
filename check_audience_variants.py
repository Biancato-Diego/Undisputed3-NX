"""Verify the two missing audience material variants and exact selector scope."""
from pathlib import Path
import json,re,subprocess,hashlib
from check_manual_vfetch import entries
root=Path(__file__).resolve().parent;work=root/'build/audience-107';work.mkdir(exist_ok=True)
lib=json.loads((root/'reports/graphics-shader-compilation.json').read_text())['library'];shaders=entries(root/lib['file'])
def parameters(index):return set(x.decode('ascii') for x in re.findall(rb'[ -~]{5,}',shaders[index][1]) if x.startswith((b'g_',b'samp')))
for current,previous in [(349,182),(264,428)]:
 assert parameters(current)==parameters(previous)-{'sampLigMapAdd'},(current,parameters(current)^parameters(previous))
assert 'g_iAudSpecPow' in parameters(264)
cpp=r'''#include "performance_profile.inc"
#include <cstdio>
#include <initializer_list>
int main(){unsigned cases=0,changed=0;
 for(bool crowd:{false,true}){
  ufc3::gpu::overlay::crowd.store(crowd);
  for(unsigned vs=0;vs<535;++vs)for(unsigned ps=0;ps<535;++ps){
   const bool old=!crowd&&vs==201&&(ps==182||ps==428);
   const bool expected=!crowd&&vs==201&&(ps==182||ps==428||ps==349||ps==264);
   if(ufc3::gpu::performance::SkipAudience(vs,ps)!=expected)return 1;
   changed+=old!=expected;++cases;
  }
 }
 if(changed!=2)return 2;
 printf("%u %u\n",cases,changed);
}'''
(work/'test.cpp').write_text(cpp)
cmd=['C:/BuildTools/VC/Tools/Llvm/x64/bin/clang-cl.exe','/nologo','/std:c++20','/EHsc','/O2','/I'+str(root/'game/ports/switch/graphics'),str(work/'test.cpp'),'/Fe:'+str(work/'test.exe')]
(work/'build.cmd').write_text('@echo off\ncall "C:/BuildTools/VC/Auxiliary/Build/vcvars64.bat" >nul\n'+subprocess.list2cmdline(cmd)+'\n')
p=subprocess.run(['cmd.exe','/d','/c',str(work/'build.cmd')],capture_output=True,text=True);assert p.returncode==0,p.stdout+p.stderr
cases,changed=map(int,subprocess.check_output([str(work/'test.exe')],text=True).split())
r=dict(result='PASS',cases=cases,changed_selector_pairs=changed,all_shader_pairs_checked_in_both_crowd_modes=True,new_pairs=[[201,349],[201,264]],existing_pairs=[[201,182],[201,428]],parameter_sets_match_except_additive_lightmap=True,shader_original_sha256={str(i):hashlib.sha256(shaders[i][1]).hexdigest() for i in [201,182,428,349,264]},source_sha256=hashlib.sha256((root/'game/ports/switch/graphics/performance_profile.inc').read_bytes()).hexdigest(),switch_visual_verification=False,hardware_fps_measured=False)
(root/'reports/audience-variants-0.107.json').write_text(json.dumps(r,indent=2));print(json.dumps(r,indent=2))
