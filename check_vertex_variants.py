from pathlib import Path
import subprocess,json,hashlib
root=Path.cwd();w=root/'build/variant-host-087';w.mkdir(exist_ok=True)
cpp='''#include <cstdio>
#include <cstdlib>
#include <io.h>
#include <fcntl.h>
#include "precompiled_variants.inc"
int main(int argc,char**argv){_setmode(_fileno(stdout),_O_BINARY);if(argc!=3)return 2;uint64_t h=strtoull(argv[1],nullptr,16);uint32_t m=strtoul(argv[2],nullptr,16);auto wanted=ufc3::gpu::precompiled::SelectOutputs(h,m);auto b=ufc3::gpu::precompiled::GetVariant(h,wanted);if(ufc3::gpu::precompiled::HasVariant(h,m)){if(wanted!=m)return 3;}else if(wanted!=0xffffffffu)return 4;fwrite(b.data(),1,b.size(),stdout);}
'''
(w/'test.cpp').write_text(cpp)
args=['C:/BuildTools/VC/Tools/Llvm/x64/bin/clang-cl.exe','/nologo','/std:c++20','/EHsc','/O2','/I'+str(root/'game/ports/switch/graphics'),str(w/'test.cpp'),'/Fe:'+str(w/'test.exe')]
(w/'build.cmd').write_text('@echo off\ncd /d "%~dp0"\ncall "C:/BuildTools/VC/Auxiliary/Build/vcvars64.bat" >nul\n'+subprocess.list2cmdline(args)+'\n');p=subprocess.run(['cmd.exe','/d','/c',str(w/'build.cmd')],capture_output=True,text=True);assert p.returncode==0,p.stdout+p.stderr
r=json.loads((root/'reports/vertex-variants-0.87.json').read_text());base=json.loads((root/'reports/precompiled-instances-candidate.json').read_text());cases=0
for v in r['variants']:
 result=subprocess.check_output([str(w/'test.exe'),v['fingerprint'],f'{v["mask"]:x}']);assert result==(root/v['file']).read_bytes();cases+=1
 original=next(x for x in base['shaders'] if x['index']==v['vs'])
 for mask in [0,0xffffffff,0xdeadbeef]:
  result=subprocess.check_output([str(w/'test.exe'),v['fingerprint'],f'{mask:x}']);assert result==(root/original['dksh_file']).read_bytes();cases+=1
for h in ['0','1','ffffffffffffffff']:
 assert not subprocess.check_output([str(w/'test.exe'),h,'1']);cases+=1
r['host_lookup_cases']=cases;r['fallback_program_bytes_preserved']=True;(root/'reports/vertex-variants-0.87.json').write_text(json.dumps(r,indent=2));print(cases,'PASS')
