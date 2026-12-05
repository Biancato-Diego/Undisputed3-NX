from pathlib import Path
import struct,subprocess,json,hashlib
from check_manual_vfetch import entries
root=Path.cwd();w=root/'build/shader-reload-091';w.mkdir(exist_ok=True);E=entries(root/'build/graphics/particle-0.83/ufc3_shaders.dslib');cpp=['#include <vector>','#include <cstdio>','#include <cstdlib>','#include "shader_reload.inc"','int main(){unsigned cases=0;']
words_total=0
for _,b,_ in E:
 u=lambda p:struct.unpack_from('>I',b,p)[0];h=u(24);start=u(4)+u(h);n=u(h+4)//4;words=[u(start+4*i) for i in range(n)];words_total+=n
 cpp+=['{std::vector<uint32_t> original={'+','.join(map(str,words))+'};auto changed=original;', 'if(!ufc3::gpu::shader_reload::Reuse(true,original,original)||ufc3::gpu::shader_reload::Reuse(false,original,original))return 1;cases+=2;', 'for(unsigned i=0;i<original.size();++i){changed=original;changed[i]^=0x10000;if(ufc3::gpu::shader_reload::Reuse(true,changed,original))return 2;++cases;}', 'changed=original;changed.push_back(0);if(ufc3::gpu::shader_reload::Reuse(true,changed,original))return 3;++cases;','}']
cpp+=['if(ufc3::gpu::shader_reload::Reuse(true,{},{}))return 4;++cases;printf("%u\\n",cases);','}'];(w/'test.cpp').write_text('\n'.join(cpp))
args=['C:/BuildTools/VC/Tools/Llvm/x64/bin/clang-cl.exe','/nologo','/std:c++20','/EHsc','/O2','/I'+str(root/'game/ports/switch/graphics'),str(w/'test.cpp'),'/Fe:'+str(w/'test.exe')];(w/'build.cmd').write_text('@echo off\ncd /d "%~dp0"\ncall "C:/BuildTools/VC/Auxiliary/Build/vcvars64.bat" >nul\n'+subprocess.list2cmdline(args)+'\n');p=subprocess.run(['cmd.exe','/d','/c',str(w/'build.cmd')],capture_output=True,text=True);assert p.returncode==0,p.stdout+p.stderr
cases=int(subprocess.check_output([str(w/'test.exe')],text=True));assert cases==words_total+535*3+1
src=(root/'game/ports/switch/graphics/ufc3_gpu.cpp').read_text();a=src.index('  void ShaderLoaded');b=src.index('  void Draw()',a);section=src[a:b];assert section.index('shader_reload::Reuse')<section.index('Global().Identificar') and 'ps_microcode_ = microcode_' in section
r=dict(result='PASS',cases=cases,real_original_shader_containers=535,every_microcode_word_mutated=True,unbound_stage_and_empty_code_rejected=True,new_code_length_rejected=True,identical_immediate_shader_reload_skipped=True,helper_sha256=hashlib.sha256((root/'game/ports/switch/graphics/shader_reload.inc').read_bytes()).hexdigest(),hardware_fps_measured=False)
(root/'reports/shader-reload-0.91.json').write_text(json.dumps(r,indent=2));print(json.dumps(r))
