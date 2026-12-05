"""Execute the shipped native-blob lookup and the compiler wait boundaries."""
from pathlib import Path
import json,hashlib,subprocess
root=Path(__file__).resolve().parent;gpu=root/'game/ports/switch/graphics';work=root/'build/precompiled-host-082';work.mkdir(exist_ok=True)
proof=json.loads((root/'reports/precompiled-instances-candidate.json').read_text())
cpp='''#include <cstdio>
#include <io.h>
#include <fcntl.h>
#include <cstdlib>
#include <future>
#include <chrono>
#include "precompiled_instances.inc"
#include "compiler_wait.inc"
int main(int argc,char**argv){
 if(argc==2){_setmode(_fileno(stdout),_O_BINARY);auto bytes=ufc3::gpu::precompiled::Get(std::strtoull(argv[1],nullptr,16));return std::fwrite(bytes.data(),1,bytes.size(),stdout)==bytes.size()?0:1;}
 using namespace ufc3::gpu::compiler_wait;unsigned cases=0;
 for(unsigned ready=0;ready<24;++ready){std::promise<int> p;auto future=p.get_future();unsigned polls=0;
  for(;;){if(polls==ready)p.set_value(1);
   if(future.wait_for(std::chrono::seconds(0))==std::future_status::ready)break;
   ++polls;if(Expired(polls))std::abort();
  }
  if(polls!=ready||future.get()!=1)std::abort();++cases;
 }
 for(unsigned polls=0;polls<=25;++polls){if(Expired(polls)!=(polls>=24))std::abort();++cases;}
 if(kPollSeconds*kMaxPolls!=120)std::abort();
 if(!ufc3::gpu::precompiled::Get(0).empty()||!ufc3::gpu::precompiled::Get(1).empty())std::abort();
 std::printf("%u\\n",cases);
}'''
(work/'check.cpp').write_text(cpp)
args=['C:/BuildTools/VC/Tools/Llvm/x64/bin/clang-cl.exe','/nologo','/std:c++20','/EHsc','/O2','/I'+str(gpu),str(work/'check.cpp'),'/Fe:'+str(work/'check.exe')]
(work/'build.cmd').write_text('@echo off\ncd /d "%~dp0"\ncall "C:/BuildTools/VC/Auxiliary/Build/vcvars64.bat" >nul\n'+subprocess.list2cmdline(args)+'\n')
p=subprocess.run(['cmd.exe','/d','/c',str(work/'build.cmd')],capture_output=True,text=True);assert p.returncode==0,p.stdout+p.stderr
for row in proof['shaders']:
 data=subprocess.check_output([str(work/'check.exe'),row['fingerprint']]);assert data==(root/row['dksh_file']).read_bytes()
 assert hashlib.sha256(data).hexdigest()==row['dksh_sha256']
assert not subprocess.check_output([str(work/'check.exe'),'0'])
cases=int(subprocess.check_output([str(work/'check.exe')],text=True))
source=(gpu/'dibujos.cpp').read_text();assert source.index('precompiled::GetVariant(info.huella,variante)')<source.index('cache_.Buscar(clave_cache)')
assert 'ufc3::gpu::instance::Enabled(entrada.numero)' in source
compiler=(gpu/'compilador.cpp').read_text();assert 'kPollSeconds' in compiler and 'Expired(polls)' in compiler
assert 'seconds(15)' not in compiler and '120 seconds' in compiler
r=dict(result='PASS',native_blob_cases=len(proof['shaders']),wait_policy_cases=cases,actual_production_lookup_used=True,
 embedded_bytes_identical_to_host_uam_output=True,unknown_spirv_fingerprint_rejected=True,
 native_lookup_before_runtime_compilation=True,shaders=[r['index'] for r in proof['shaders']],
 header_sha256=hashlib.sha256((gpu/'precompiled_instances.inc').read_bytes()).hexdigest(),
 wait_helper_sha256=hashlib.sha256((gpu/'compiler_wait.inc').read_bytes()).hexdigest(),
 actual_switch_loading_verified=False)
(root/'reports/precompiled-instances-host-candidate.json').write_text(json.dumps(r,indent=2));print(json.dumps(r,indent=2))
