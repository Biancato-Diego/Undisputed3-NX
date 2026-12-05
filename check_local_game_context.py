from pathlib import Path
import hashlib,json,subprocess
root=Path(__file__).resolve().parent;work=root/'build/local-context-0.73';work.mkdir(exist_ok=True)
cpp=work/'check.cpp';exe=work/'check.exe'
cpp.write_text(r'''
#include "local_game_context.inc"
#include <cstring>
#include <cstdlib>
#include <cstdio>
#include <thread>
using namespace ufc3::nx::xgi;
unsigned cases=0;
void check(bool value){++cases;if(!value){std::fprintf(stderr,"case %u",cases);std::abort();}}
int main(){
 Store state;std::array<uint8_t,8192> memory{};
 auto put=[&](unsigned off,uint32_t v){memory[off]=v>>24;memory[off+1]=v>>16;memory[off+2]=v>>8;memory[off+3]=v;};
 auto read=[&](uint32_t p,void* out,uint32_t n){if(p>memory.size() || n>memory.size()-p)return false;std::memcpy(out,memory.data()+p,n);return true;};
 for(unsigned user=0;user<4;++user){
  put(64,user);put(80,17);put(84,user+123);const auto snapshot=memory;
  check(state.Dispatch(0xB0006,64,24,read)==0 && memory==snapshot);
  uint32_t output=0;check(state.Context(user,17,output)&&output==user+123);
  put(84,999);check(state.Dispatch(0xB0006,64,0,read)==0);check(state.Context(user,17,output)&&output==999);
  put(84,4);put(88,512);put(512,0x11223344);
  check(state.Dispatch(0xB0007,64,28,read)==0);memory[512]=99;
  std::vector<uint8_t> property;check(state.Property(user,17,property)&&property==std::vector<uint8_t>({0x11,0x22,0x33,0x44}));
  put(84,0);put(88,0);check(state.Dispatch(0xB0007,64,0,read)==0);check(state.Property(user,17,property)&&property.empty());
 }
 put(64,0);put(80,100);put(84,4097);check(state.Dispatch(0xB0007,64,28,read)==kInvalid);
 check(state.Dispatch(0xB0007,0,28,read)==kInvalid);check(state.Dispatch(0xB0006,64,28,read)==kInvalid);
 put(64,4);check(state.Dispatch(0xB0006,64,24,read)==kInvalid);put(64,0);
 check(state.Dispatch(0xB0006,0xfffffff8,24,read)==kInvalid);check(state.Dispatch(0xB0006,8180,24,read)==kInvalid);
 check(state.Dispatch(0xB0008,64,24,read)==kMissing);put(84,16);put(88,8190);check(state.Dispatch(0xB0007,64,28,read)==kInvalid);
 for(unsigned i=0;i<63;++i){put(80,1000+i);put(84,i);check(state.Dispatch(0xB0006,64,24,read)==0);}
 put(80,9999);check(state.Dispatch(0xB0006,64,24,read)==kLimit);
 put(80,17);put(84,48);check(state.Dispatch(0xB0006,64,24,read)==0);
 std::array<std::thread,4> threads;
 for(unsigned u=0;u<4;++u)threads[u]=std::thread([&,u]{for(unsigned j=0;j<1000;++j){uint32_t value;if(!state.Context(u,17,value))std::abort();}});
 for(auto& t:threads)t.join();check(true);
 std::printf("%u\n",cases);
}
''',encoding='utf-8')
cmd=['C:/BuildTools/VC/Tools/Llvm/x64/bin/clang-cl.exe','/nologo','/std:c++20','/O2','/EHsc',
 '/I'+str(root/'game/ports/switch'),str(cpp),'/Fe:'+str(exe)]
batch=work/'build.cmd';batch.write_text('@echo off\ncd /d "%~dp0"\ncall "C:/BuildTools/VC/Auxiliary/Build/vcvars64.bat" >nul\n'+subprocess.list2cmdline(cmd)+'\n')
p=subprocess.run(['cmd.exe','/d','/c',str(batch)],capture_output=True,text=True);assert not p.returncode,p.stdout+p.stderr
cases=int(subprocess.check_output([str(exe)],text=True).strip());assert cases==106
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
result=dict(result='PASS',version='0.73.0',cases=cases,concurrent_read_checks=4000,
 production_store_sha256=sha(root/'game/ports/switch/local_game_context.inc'),
 harness_sha256=sha(cpp),executable_sha256=sha(exe),scope='Local state, validation, payload copies, quotas; no Horizon events or Xbox Live')
(root/'reports/local-game-context-host-verification-0.73.json').write_text(json.dumps(result,indent=2),encoding='utf-8')
print(json.dumps(result,indent=2))
