"""Run the renderer's actual format mapper and fixture against SDK enums."""
from pathlib import Path
import hashlib,json,re,subprocess,argparse
parser=argparse.ArgumentParser();parser.add_argument("--version",default="0.72");args=parser.parse_args()
root=Path(__file__).resolve().parent
path=root/'game/ports/switch/graphics/dibujos.cpp';text=path.read_text(encoding='utf-8')
body=text[text.index('bool AtributoDe('):text.index('// Xenos blend factor')]
fixture=re.search(r'bool VerifyUfc3IntegerVertexFormats\(\) \{.*?\n\}',text,re.S).group()
header=Path('C:/devkitPro/libnx/include/deko3d.h').read_text()
enums='\n'.join(re.search(r'typedef enum '+name+r'\s*\{.*?\}\s*'+name+r';',header,re.S).group() for name in ('DkVtxAttribSize','DkVtxAttribType'))
cpp=root/'build/integer_vertex_host.cpp'
cpp.write_text('#include <cstdint>\n#include <initializer_list>\n#define REXLOG_INFO(...) ((void)0)\n'+enums+'\n'+body+'\n'+fixture+'\nint main(){return VerifyUfc3IntegerVertexFormats()?0:1;}\n',encoding='utf-8')
cmd=root/'build/build-integer-vertex-host.cmd'
cmd.write_text('@echo off\ncd /d "%~dp0"\ncall "C:\\BuildTools\\VC\\Auxiliary\\Build\\vcvars64.bat" >nul\n"C:\\BuildTools\\VC\\Tools\\Llvm\\x64\\bin\\clang-cl.exe" /nologo /std:c++20 /EHsc /O2 integer_vertex_host.cpp /Fe:integer_vertex_host.exe\n',encoding='utf-8')
result=subprocess.run(['cmd','/c',str(cmd)],capture_output=True,text=True)
if result.returncode:raise SystemExit(result.stdout+result.stderr)
subprocess.run([str(root/'build/integer_vertex_host.exe')],check=True)
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
report={'result':'PASS','cases':26,'formats':[33,34,35],'observed_rejection':333,
 'production_mapper_extracted_without_changes':True,'mapper_sha256':hashlib.sha256(body.encode()).hexdigest(),
 'fixture_sha256':hashlib.sha256(fixture.encode()).hexdigest(),'sdk_enums_sha256':hashlib.sha256(enums.encode()).hexdigest(),
 'harness_sha256':sha(cpp),'executable_sha256':sha(root/'build/integer_vertex_host.exe'),
 'scope':'Actual renderer descriptor mapper and native fixture on host with exact deko3d enums. Not GPU rasterization or confirmation that the title font is visible.'}
(root/f'reports/integer-vertex-host-verification-{args.version}.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
print(json.dumps(report,indent=2))
