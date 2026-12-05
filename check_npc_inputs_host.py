from pathlib import Path
import subprocess,json,hashlib
r=Path(__file__).resolve().parent;w=r/'build/npc-inputs-0128';w.mkdir(exist_ok=True)
cpp=r'''
#include "npc_inputs.inc"
#include <vector>
#include <array>
#include <fstream>
#include <cstdlib>
unsigned checks=0;void Check(bool v){++checks;if(!v)std::abort();}
int main(){using namespace ufc3::gpu::npc_capture;uint32_t fetch[192]{};
 std::vector<uint8_t> memory(65536);for(size_t i=0;i<memory.size();++i)memory[i]=uint8_t(i*13);
 for(unsigned i=0;i<2;++i){auto*f=fetch+i*6;f[0]=(1<<22)|2;f[1]=((i+1)<<12)|0x54;f[2]=31|(31<<13);f[5]=1<<9;Check(LinearBc3Bytes(f)==1024);}
 uint32_t code[]={0x11223344,0xaabbccdd};VertexHead vertices[]={{memory.data()+12288,32,0,2,8}};
 for(unsigned i=0;i<1000;++i)Check(!Dump(0,238,295,nullptr,{}, {},nullptr,"."));
 Check(!Dump(1,109,156,nullptr,{}, {},nullptr,"."));
 Check(Dump(1,238,295,fetch,code,vertices,memory.data(),"."));Check(!Dump(1,238,295,fetch,code,vertices,memory.data(),"."));
 for(unsigned i=0;i<2;++i){std::ifstream f("npc_c1_t"+std::to_string(i)+".bc3",std::ios::binary);std::vector<uint8_t> data((std::istreambuf_iterator<char>(f)),{});Check(data.size()==1024);for(unsigned j=0;j<1024;++j)Check(data[j]==memory[((i+1)<<12)+j]);}
 std::ifstream f("npc_c1_v0.bin",std::ios::binary);std::vector<uint8_t> data((std::istreambuf_iterator<char>(f)),{});Check(data.size()==32);for(unsigned j=0;j<32;++j)Check(data[j]==memory[12288+j]);f.close();
 for(unsigned test=0;test<6;++test){auto bad=std::array<uint32_t,6>{};std::copy(fetch,fetch+6,bad.begin());if(test==0)bad[0]|=0x80000000;if(test==1)bad[1]=(bad[1]&~63u)|19;if(test==2)bad[5]=0;if(test==3)bad[0]=2;if(test==4)bad[2]=4095;if(test==5)bad[1]=0x1ffff054,bad[2]=1023|(1023<<13),bad[0]=(32<<22)|2;Check(!LinearBc3Bytes(bad.data()));}
 for(const char* name:{"npc_c1_inputs.txt","npc_c1_vs.bin","npc_c1_t0.bc3","npc_c1_t1.bc3","npc_c1_v0.bin"})Check(std::remove(name)==0);
 printf("PASS %u checks;raw texture/active-vertex byte equality;inactive capture admission;bounded sizes\n",checks);
}
'''
(w/'test.cpp').write_text(cpp)
args=['C:/BuildTools/VC/Tools/Llvm/x64/bin/clang-cl.exe','/nologo','/std:c++20','/EHsc','/O2','/I'+str(r/'game/ports/switch/graphics'),'test.cpp','/Fe:test.exe']
(w/'build.cmd').write_text('@echo off\ncd /d "%~dp0"\ncall "C:/BuildTools/VC/Auxiliary/Build/vcvars64.bat" >nul\n'+subprocess.list2cmdline(args)+'\n')
p=subprocess.run(['cmd.exe','/d','/c',str(w/'build.cmd')],capture_output=True,text=True);assert p.returncode==0,p.stdout+p.stderr
out=subprocess.check_output([str(w/'test.exe')],cwd=w,text=True).strip();assert out.startswith('PASS'),out
proof=dict(result='PASS',version='0.136.0',output=out,manual_capture_ids_reserved=True,texture_and_active_vertex_bytes_preserved=True,green_skin_fixed=False,source_sha256=hashlib.sha256((r/'game/ports/switch/graphics/npc_inputs.inc').read_bytes()).hexdigest())
(r/'reports/npc-inputs-host-0.136.json').write_text(json.dumps(proof,indent=2));print(out)
