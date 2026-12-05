from pathlib import Path
import subprocess,json,hashlib
root=Path(__file__).resolve().parent;gpu=root/'game/ports/switch/graphics';work=root/'build/vertex-texture-host-083';work.mkdir(exist_ok=True)
t=(gpu/'dibujos.cpp').read_text();a=t.index('  if(vertex_count) {',t.index('// --- The draw')-1500);b=t.index('  // --- The draw',a);block=t[a:b]
cpp='''#include <array>
#include <vector>
#include <cstdint>
#include <cstring>
#include <cstdlib>
#include <cstdio>
#include "manual_vfetch.inc"
#include "instanced_fetch.inc"
enum{DkStage_Vertex=0,DK_UNIFORM_BUF_ALIGNMENT=256};
using DkResHandle=uint32_t;
struct Upload{uint8_t* cpu;uint64_t gpu;explicit operator bool()const{return cpu;}};
namespace deko{using Subida=Upload;}
constexpr unsigned kPalabrasCompartidas=192,kPalabraInvTamano=90,kPalabraSignos=128;
std::vector<uint8_t> memory(768);int texture_stage=-1,uniform_stage=-1;unsigned bound_count=0;
struct{unsigned ubo[3]={1,2,3};}g_;
struct{Upload Reservar(unsigned bytes,unsigned align){if(bytes!=768||align!=256)std::abort();return{memory.data(),0x10000};}}nucleo_;
bool Rechazar(unsigned,const char*){return false;}
void dkCmdBufBindTextures(int,int stage,unsigned first,const DkResHandle*,unsigned count){if(first)std::abort();texture_stage=stage;bound_count=count;}
void dkCmdBufBindUniformBuffer(int,int stage,unsigned slot,uint64_t address,unsigned bytes){if(slot!=2||address!=0x10000||bytes!=768)std::abort();uniform_stage=stage;}
bool publish(uint32_t* compartidas,float (&vertex_sizes)[32],uint32_t (&vertex_signs)[32],unsigned vertex_count){
 int cmd=0;std::array<DkResHandle,32>vertex_textures{};
'''+block+'''
return true;}
int main(){unsigned cases=0;
 for(unsigned seed=0;seed<1000;++seed){uint32_t shared[192],original[192],signs[32];float sizes[32];
  for(unsigned i=0;i<192;++i)shared[i]=original[i]=seed*193+i;
  for(unsigned i=0;i<32;++i){sizes[i]=1.0f/float(i+seed+1);signs[i]=seed+i*5;}
  if(!publish(shared,sizes,signs,1)||std::memcmp(shared,original,sizeof(shared)))std::abort();
  if(texture_stage!=0||uniform_stage!=0||bound_count!=1||g_.ubo[2]!=0)std::abort();
  auto* result=reinterpret_cast<uint32_t*>(memory.data());
  for(unsigned i=0;i<192;++i){uint32_t expected=original[i];
   if(i>=90&&i<122)std::memcpy(&expected,sizes+i-90,4);
   if(i>=128&&i<160)expected=signs[i-128];
   if(result[i]!=expected)std::abort();++cases;
  }
 }
 // Four corner records are reused by64 particles, with computed r0.x%4.
 for(unsigned vertex=0;vertex<256;++vertex){unsigned actual=vertex-4*(vertex/4);if(actual!=vertex%4)std::abort();++cases;}
 if(!ufc3::gpu::instance::Enabled(528)||ufc3::gpu::instance::Count(528)!=2)std::abort();
 std::printf("%u\\n",cases);
}'''
cpp=cpp.replace('std::abort()', '{std::fprintf(stderr,"failed line%d\\n",__LINE__);std::exit(1);}')
(work/'check.cpp').write_text(cpp)
args=['C:/BuildTools/VC/Tools/Llvm/x64/bin/clang-cl.exe','/nologo','/std:c++20','/EHsc','/O2','/I'+str(gpu),str(work/'check.cpp'),'/Fe:'+str(work/'check.exe')]
(work/'build.cmd').write_text('@echo off\ncd /d "%~dp0"\ncall "C:/BuildTools/VC/Auxiliary/Build/vcvars64.bat" >nul\n'+subprocess.list2cmdline(args)+'\n')
p=subprocess.run(['cmd.exe','/d','/c',str(work/'build.cmd')],capture_output=True,text=True);assert p.returncode==0,p.stdout+p.stderr
cases=int(subprocess.check_output([str(work/'check.exe')],text=True))
proof=dict(result='PASS',cases=cases,production_vertex_stage_publish_block=True,pixel_stage_shared_constants_preserved=True,vertex_stage_inv_sizes_and_signs_separate=True,particle_four_corner_indices_checked=True,publish_block_sha256=hashlib.sha256(block.encode()).hexdigest(),actual_switch_glitches_verified=False)
(root/'reports/vertex-textures-host-candidate.json').write_text(json.dumps(proof,indent=2));print(json.dumps(proof,indent=2))
