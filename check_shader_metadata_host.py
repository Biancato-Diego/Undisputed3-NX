from pathlib import Path
import subprocess,json,hashlib
root=Path(__file__).resolve().parent;w=root/'build/shader-metadata-host';w.mkdir(exist_ok=True)
cpp=r'''#include "shader_metadata.inc"
#include <unordered_map>
#include <array>
#include <cstdio>
#include <cstdlib>
struct Shader{};struct Info{unsigned value=0;};
struct Map:std::unordered_map<const Shader*,Info>{unsigned lookups=0;Info& operator[](const Shader* p){++lookups;return std::unordered_map<const Shader*,Info>::operator[](p);}};
void check(bool v){if(!v)std::abort();}
int main(){std::array<Shader,10000> keys;Map m;ufc3::gpu::RecentMetadata<Shader,Info> cache;
 for(unsigned i=0;i<20000;++i){auto* key=&keys[i%2];auto& value=cache.Get(key,m);check(&value==&m.at(key));value.value=i;check(m.at(key).value==i);}check(m.lookups==2);
 auto* retained=&cache.Get(&keys[0],m);for(unsigned i=2;i<keys.size();++i)m[&keys[i]].value=i;
 check(&cache.Get(&keys[0],m)==retained);m.at(&keys[0]).value=123456;check(cache.Get(&keys[0],m).value==123456);
 for(unsigned i=0;i<10000;++i){auto* key=&keys[(i*7919)%keys.size()];check(&cache.Get(key,m)==&m.at(key));}
 puts("30002 cases PASS; repeated VS/PS map lookups 20000 -> 2");}
'''
(w/'test.cpp').write_text(cpp);args=['C:/BuildTools/VC/Tools/Llvm/x64/bin/clang-cl.exe','/nologo','/std:c++20','/EHsc','/O2','/I'+str(root/'game/ports/switch/graphics'),'test.cpp','/Fe:test.exe']
cmd=w/'build.cmd';cmd.write_text('@echo off\ncd /d "%~dp0"\ncall "C:/BuildTools/VC/Auxiliary/Build/vcvars64.bat" >nul\n'+subprocess.list2cmdline(args)+'\n');p=subprocess.run(['cmd.exe','/d','/c',str(cmd)],capture_output=True,text=True);assert p.returncode==0,p.stdout+p.stderr
print(subprocess.check_output([str(w/'test.exe')],cwd=w,text=True))
shader=root/'game/ports/switch/graphics/shader_metadata.inc';r=dict(result='PASS',version='0.113.0',cases=30002,live_map_references_preserved=True,rehash_eviction_and_mutation_checked=True,repeated_two_shader_lookups_before=20000,repeated_two_shader_lookups_after=2,source_sha256=hashlib.sha256(shader.read_bytes()).hexdigest(),hardware_performance_verified=False)
(root/'reports/shader-metadata-host-0.113.json').write_text(json.dumps(r,indent=2))
