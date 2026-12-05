"""Compile the exact runtime specialization of the two instanced shaders on PC."""
from pathlib import Path
import json,subprocess,hashlib,struct
root=Path(__file__).resolve().parent;work=root/'build/graphics/precompiled-0.82';work.mkdir(parents=True,exist_ok=True)
proof=json.loads((root/'reports/instanced-fetch-shader-candidate.json').read_text());rows=[]
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def run(args,log):
 with log.open('w') as f:subprocess.run([str(a) for a in args],stdout=f,stderr=subprocess.STDOUT,check=True)
(work/'hash.cpp').write_text('''#include <cstdio>
#include <fstream>
#include <vector>
#include <iterator>
#define XXH_INLINE_ALL
#include <xxhash.h>
int main(int argc,char**argv){if(argc!=2)return 2;std::ifstream f(argv[1],std::ios::binary);std::vector<char>b((std::istreambuf_iterator<char>(f)),{});if(b.empty())return 1;std::printf("%016llx",(unsigned long long)XXH3_64bits(b.data(),b.size()));}
''')
args=['C:/BuildTools/VC/Tools/Llvm/x64/bin/clang-cl.exe','/nologo','/std:c++20','/EHsc','/O2','/I'+str(root/'external/rexglue-win/win-amd64/include'),str(work/'hash.cpp'),'/Fe:'+str(work/'hash.exe')]
(work/'build.cmd').write_text('@echo off\ncd /d "%~dp0"\ncall "C:/BuildTools/VC/Auxiliary/Build/vcvars64.bat" >nul\n'+subprocess.list2cmdline(args)+'\n')
run(['cmd.exe','/d','/c',work/'build.cmd'],work/'hash-build.log')
header=['#pragma once','#include <cstdint>','#include <span>','namespace ufc3::gpu::precompiled {']
for row in proof['compiled']:
 name=row['shader'];spv=root/'build/graphics/instance-0.81/spirv'/(name+'.spv');assert sha(spv)==row['spirv_sha256']
 glsl=work/(name+'.glsl');dksh=glsl.with_suffix('.dksh')
 run([root/'build/graphics/manual-vfetch-0.72/host/spirv-to-deko-glsl.exe',spv,glsl,'0','0xFFFFFFFF'],glsl.with_suffix('.cross.log'))
 run(['C:/devkitPro/tools/bin/uam.exe','-s','vert','-o',dksh,glsl],glsl.with_suffix('.uam.log'))
 data=dksh.read_bytes();assert data[:4]==b'DKSH' and len(data)<1<<20
 fingerprint=int(subprocess.check_output([str(work/'hash.exe'),str(spv)],text=True),16)
 index=row['index'];header.append(f'alignas(256) inline constexpr uint8_t kShader{index}[]={{')
 header.extend(','.join(str(v) for v in data[i:i+32])+',' for i in range(0,len(data),32));header.append('};')
 rows.append(dict(index=index,spirv_sha256=sha(spv),fingerprint=f'{fingerprint:016x}',specialization=0,outputs=0xFFFFFFFF,dksh_bytes=len(data),dksh_file=dksh.relative_to(root).as_posix(),dksh_sha256=sha(dksh),glsl_sha256=sha(glsl)))
header.append('inline std::span<const uint8_t> Get(uint64_t fingerprint) {')
for row in rows:header.append(f' if(fingerprint==UINT64_C(0x{row["fingerprint"]}))return kShader{row["index"]};')
header+=[' return {};','}','}']
p=root/'game/ports/switch/graphics/precompiled_instances.inc';p.write_text('\n'.join(header)+'\n')
r=dict(result='PASS',version='0.82.0',exact_runtime_specialization=0,whole_output_variant=0xFFFFFFFF,shaders=rows,shader_library=proof['library'],header_sha256=sha(p),actual_switch_loading_verified=False)
(root/'reports/precompiled-instances-candidate.json').write_text(json.dumps(r,indent=2));print(json.dumps(r,indent=2))
