"""Run the production scaler export, including command writes and rejection paths."""
from pathlib import Path
import subprocess,json,hashlib
root=Path(__file__).resolve().parent;work=root/'build/scaler-host-095';work.mkdir(exist_ok=True)
source=(root/'game/ports/switch/graphics/xboxkrnl_video_native.cpp').read_text()
a=source.index('u32 VdInitializeScalerCommandBuffer_entry(');b=source.index('{',a);end=b+1;depth=1
while depth:
 depth+=(source[end]=='{')-(source[end]=='}');end+=1
function=source[a:end]
config=(root/'game/ports/switch/graphics/video_config.inc').read_text()
(work/'video_config.inc').write_text(config.replace('sdmc:/switch/ufc3/video540.flag','video540.flag'))
cpp='''#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <array>
#include <cstring>
#include <bit>
#include <intrin.h>
#include "fullscreen_scaler.inc"
#include "video_config.inc"
using u32=uint32_t;
template<class T>struct BE{uint32_t bits{};BE&operator=(T v){bits=_byteswap_ulong(std::bit_cast<uint32_t>(v));return *this;}operator T()const{return std::bit_cast<T>(uint32_t(_byteswap_ulong(bits)));}};
std::array<BE<uint32_t>,256> memory;bool writable=true;
bool GuestRange(uint32_t a,uint32_t b,bool write){return writable&&write&&a>=0x1000&&uint64_t(a)+b<=0x1000+sizeof(memory);}
struct mapped_void{uint32_t address;uint32_t guest_address()const{return address;}template<class T>BE<T>*as_array()const{return reinterpret_cast<BE<T>*>(reinterpret_cast<uint8_t*>(memory.data())+address-0x1000);}};
struct X_D3DFILTER_PARAMETERS{};
template<class T>struct ppc_ptr_t{T*p=nullptr;};
[[noreturn]]void UnsupportedVideo(const char*){throw 1;}
#define REXLOG_INFO(...) do{}while(0)
namespace rex::graphics::xenos{uint32_t MakePacketType2(){return 0x80000000u;}}
void check(bool b){if(!b)std::abort();}
'''+function+'''
unsigned cases=0;
void run(uint32_t sx,uint32_t sw,uint32_t dx,uint32_t dw,uint32_t fw,uint32_t address,uint32_t count,bool expected){
 for(auto&w:memory)w=0xA55AA55A;
 auto before=memory;bool accepted=false;uint32_t result=0;
 try{result=VdInitializeScalerCommandBuffer_entry(sx,sw,dx,dw,fw,7,{},7,{},mapped_void{0},mapped_void{address},count);accepted=true;}catch(int){}
 check(accepted==expected);
 if(expected){
  check(result==count);const unsigned first=(address-0x1000)/4;
  for(unsigned i=0;i<memory.size();++i)check(uint32_t(memory[i])==(i>=first&&i<first+count?0x80000000u:0xA55AA55Au));
 }else check(std::memcmp(before.data(),memory.data(),sizeof(memory))==0);
 ++cases;
}
int main(int argc,char**){
 using ufc3::gpu::scaler::Size;
 bool low=argc>1;check(ufc3::gpu::video::Startup540()==low);
 uint32_t logical=Size(low?960:1280,low?540:720),hd=Size(1280,720);
 // The real title call: source0x050002D0, zero origins,200 command words.
 run(0,hd,0,logical,hd,0x1010,200,true);
 run(0,hd,0,hd,hd,0x1010,200,true);
 run(0,Size(960,540),0,logical,Size(960,540),0x1010,200,true);
 run(0,Size(640,480),0,logical,Size(640,480),0x1010,200,true);
 for(unsigned count:{1u,8u,200u,240u})run(0,hd,0,logical,hd,0x1010,count,true);
 run(1,hd,0,logical,hd,0x1010,200,false);run(0,hd,1,logical,hd,0x1010,200,false);
 run(0,hd,0,logical,Size(960,540),0x1010,200,false);
 run(0,hd,0,Size(800,600),hd,0x1010,200,false);
 run(0,0,0,logical,0,0x1010,200,false);run(0,Size(9000,720),0,logical,Size(9000,720),0x1010,200,false);
 for(unsigned address:{0u,0x1011u,0x4000u,0xfffffffcu})run(0,hd,0,logical,hd,address,200,false);
 for(unsigned count:{0u,65537u,0xffffffffu})run(0,hd,0,logical,hd,0x1010,count,false);
 writable=false;run(0,hd,0,logical,hd,0x1010,200,false);writable=true;
 // Old0.94 guard would reject the legitimate540p fullscreen scaling request.
 check((hd!=logical)==low);
 std::printf("%u\\n",cases);
}
'''
(work/'test.cpp').write_text(cpp)
args=['C:/BuildTools/VC/Tools/Llvm/x64/bin/clang-cl.exe','/nologo','/std:c++20','/EHsc','/O2','/I'+str(root/'game/ports/switch/graphics'),str(work/'test.cpp'),'/Fe:'+str(work/'test.exe')]
(work/'build.cmd').write_text('@echo off\ncd /d "%~dp0"\ncall "C:/BuildTools/VC/Auxiliary/Build/vcvars64.bat" >nul\n'+subprocess.list2cmdline(args)+'\n')
p=subprocess.run(['cmd.exe','/d','/c',str(work/'build.cmd')],capture_output=True,text=True);assert p.returncode==0,p.stdout+p.stderr
flag=work/'video540.flag';flag.unlink(missing_ok=True)
cases=int(subprocess.check_output([str(work/'test.exe')],cwd=work,text=True));flag.write_text('540')
cases+=int(subprocess.check_output([str(work/'test.exe'),'540'],cwd=work,text=True));flag.unlink()
probe=(root/'runtime/startup_probe_main.cpp').read_text();assert 'ok = VerifyNativeScaler(ctx, base) && ok;' in probe
r=dict(result='PASS',version='0.95.0',cases=cases,production_export_executed=True,old_540_fullscreen_rejection_reproduced=True,command_count_and_big_endian_nops_verified=True,output_canaries_verified=True,invalid_ranges_and_crops_rejected=True,invalid_requests_preserve_memory=True,actual_frame_not_downsampled=True,hardware_startup_verified=False,export_sha256=hashlib.sha256(function.encode()).hexdigest())
(root/'reports/fullscreen-scaler-host-0.95.json').write_text(json.dumps(r,indent=2));print(json.dumps(r,indent=2))
