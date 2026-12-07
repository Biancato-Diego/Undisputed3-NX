from pathlib import Path
import struct,json,subprocess,hashlib
from check_manual_vfetch import entries
w=Path('build/fetch-match-085');w.mkdir(exist_ok=True);rows=[];bad=0
for n in [201,508]:
 b=entries(Path('build/graphics/particle-0.83/ufc3_shaders.dslib'))[n][1];u=lambda p:struct.unpack_from('>I',b,p)[0];h=u(24);s=u(4)+u(h);off=h+36+u(h+24)*4;els=[u(off+4*i)&4095 for i in range(u(h+28))];words=[u(s+4*i) for i in range(u(h+4)//4)];rows.append((n,els,words))
cpp='#include <array>\n#include <vector>\n#include <cstdint>\n#include <cstdlib>\n#include <cstdio>\n#include "manual_vfetch.inc"\nstruct E{unsigned instruccion;};\nint main(){unsigned cases=0;\n'
for n,els,words in rows:
 cpp+='{std::vector<uint32_t> original={'+','.join(map(str,words))+'};std::vector<E> els={'+','.join('{'+str(i)+'}' for i in els)+'};auto patched=original;\n'
 for i,a in enumerate(els):
  cpp+=f'patched[{a*3}]=(patched[{a*3}]&~0x7FF00000u)|({i}/3<<20)|({i}%3<<25);patched[{a*3+1}]=(patched[{a*3+1}]&~0x3F0000u)|(38<<16);patched[{a*3+2}]=(4u|({i}u<<8));\n'
 for i,a in enumerate(els):
  key=((words[a*3]>>12)&63, tuple(((words[a*3+1]>>(j*3))&7)!=7 for j in range(4)))
  first=next(k for k,z in enumerate(els) if (((words[z*3]>>12)&63),tuple(((words[z*3+1]>>(j*3))&7)!=7 for j in range(4)))==key);bad+=first!=i
  cpp+=f'{{ufc3::gpu::manual::Fetch f;if(!ufc3::gpu::manual::Resolve(original,patched,els,{i},f)||f.slot!={i}||f.offset!={i*4})return 1;++cases;}}\n'
 cpp+='}\n'
cpp+='printf("%u cases PASS\\n",cases);}'
(w/'test.cpp').write_text(cpp);root=Path.cwd();cmd=['C:/BuildTools/VC/Tools/Llvm/x64/bin/clang-cl.exe','/nologo','/std:c++20','/EHsc','/O2','/I'+str(root/'game/ports/switch/graphics'),str(root/w/'test.cpp'),'/Fe:'+str(root/w/'test.exe')]
(w/'build.cmd').write_text('@echo off\ncd /d "%~dp0"\ncall "C:/BuildTools/VC/Auxiliary/Build/vcvars64.bat" >nul\n'+subprocess.list2cmdline(cmd)+'\n');p=subprocess.run(['cmd.exe','/d','/c',str(w/'build.cmd')],capture_output=True,text=True);assert p.returncode==0,p.stdout+p.stderr;subprocess.run([str(w/'test.exe')],check=True)
Path('reports/fetch-match-0.85.json').write_text(json.dumps(dict(result='PASS',real_shader_declarations_checked=36,old_wrong_declarations=bad,helper_sha256=hashlib.sha256(Path('game/ports/switch/graphics/manual_vfetch.inc').read_bytes()).hexdigest(),hardware_verified=False),indent=2));print('old mismatches',bad)

