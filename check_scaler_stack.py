"""Run the complete production preflight with a real protected page above r1."""
from pathlib import Path
import subprocess,json,hashlib
root=Path(__file__).resolve().parent;work=root/'build/scaler-stack-096';work.mkdir(exist_ok=True)
(work/'video_config.inc').write_text((root/'game/ports/switch/graphics/video_config.inc').read_text().replace('sdmc:/switch/ufc3/video540.flag','video540.flag'))
cpp=r'''#define NOMINMAX
#include <windows.h>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <array>
#include <bit>
#include <intrin.h>
#include "fullscreen_scaler.inc"
#include "video_config.inc"
void check(bool b){if(!b)std::abort();}
namespace rex {
template<class T>struct be {uint32_t bits{};be&operator=(T v){bits=_byteswap_ulong(std::bit_cast<uint32_t>(v));return *this;}operator T()const{return std::bit_cast<T>(uint32_t(_byteswap_ulong(bits)));}};
namespace memory{enum class PageAccess{kReadWrite,kNoAccess};}
}
constexpr uint32_t bottom=0x7016e000,top=0x70170000,scratch_base=0x30000000;
uint8_t* stack_memory;std::array<rex::be<uint32_t>,256> scratch_memory;bool writable=true,freed=false;
struct Heap {
 rex::memory::PageAccess QueryRangeAccess(uint32_t a,uint32_t b){return writable&&a>=bottom&&b<top?rex::memory::PageAccess::kReadWrite:rex::memory::PageAccess::kNoAccess;}
} stack_heap;
struct Memory {
 uint32_t SystemHeapAlloc(uint32_t n,uint32_t align){check(n==1024&&align==32);freed=false;return scratch_base;}
 void SystemHeapFree(uint32_t a){check(a==scratch_base&&!freed);freed=true;}
 Heap* LookupHeap(uint32_t a){return a>=bottom&&uint64_t(a)<uint64_t(top)+4096?&stack_heap:nullptr;}
 template<class T>T TranslateVirtual(uint32_t a){
  if(a>=bottom&&uint64_t(a)<uint64_t(top)+4096)return reinterpret_cast<T>(stack_memory+(a-bottom));
  check(a>=scratch_base&&uint64_t(a)<uint64_t(scratch_base)+1024);
  return reinterpret_cast<T>(reinterpret_cast<uint8_t*>(scratch_memory.data())+a-scratch_base);
 }
} mem;
namespace rex{struct Runtime{static Runtime*instance(){static Runtime r;return &r;}Memory*memory(){return &mem;}};}
union Reg{uint64_t u64;uint32_t u32;};
struct PPCContext{Reg r0,r1,r2,r3,r4,r5,r6,r7,r8,r9,r10,r11,r12,r13;uint64_t lr;};
unsigned invoked=0;uint64_t original_sp=0;
void InvokeTitleImport(const char* name,PPCContext&ctx,uint8_t*){
 check(std::strcmp(name,"VdInitializeScalerCommandBuffer")==0);
 check(ctx.r1.u64+256==original_sp&&!(ctx.r1.u32&15)&&ctx.r1.u32+112<=top);
 check(uint32_t(*mem.TranslateVirtual<rex::be<uint32_t>*>(ctx.r1.u32))==original_sp);
 const auto arg=[&](uint32_t off){return uint32_t(*mem.TranslateVirtual<rex::be<uint32_t>*>(ctx.r1.u32+off));};
 check(ctx.r3.u32==0&&ctx.r4.u32==0x050002d0&&ctx.r5.u32==0&&ctx.r7.u32==ctx.r4.u32);
 check(ctx.r6.u32==ufc3::gpu::scaler::Size(ufc3::gpu::video::Width(),ufc3::gpu::video::Height()));
 check(ctx.r8.u32==7&&ctx.r9.u32==0&&ctx.r10.u32==7&&arg(84)==0&&arg(92)==0);
 check(arg(100)==scratch_base+16&&arg(108)==200);
 for(unsigned i=0;i<200;++i)*mem.TranslateVirtual<rex::be<uint32_t>*>(arg(100)+i*4)=0x80000000u;
 ctx.r3.u32=200;++invoked;
}
#define REXLOG_INFO(...) do{}while(0)
#define REXLOG_ERROR(...) do{}while(0)
#include "scaler_preflight.inc"
int main(int argc,char**argv){
 SetErrorMode(SEM_FAILCRITICALERRORS|SEM_NOGPFAULTERRORBOX);
 stack_memory=static_cast<uint8_t*>(VirtualAlloc(nullptr,12288,MEM_RESERVE|MEM_COMMIT,PAGE_READWRITE));check(stack_memory);
 DWORD previous;check(VirtualProtect(stack_memory+8192,4096,PAGE_NOACCESS,&previous));
 if(argc>1&&std::strcmp(argv[1],"old")==0){
  // Exact failing access from0.95 and the hardware fault: r1+0x54 at the upper guard.
  std::printf("unsafe guest read %08x\n",top+84);std::fflush(stdout);
  volatile uint32_t sink=*mem.TranslateVirtual<rex::be<uint32_t>*>(top+84);return int(sink);
 }
 unsigned cases=0;
 for(uint64_t sp:{uint64_t(top),uint64_t(top-256),uint64_t(top+256),uint64_t(top-1),uint64_t(128),0x100000000ull|top}){
  std::memset(stack_memory,0xc7,8192);std::array<uint8_t,8192> before;std::memcpy(before.data(),stack_memory,8192);
  PPCContext ctx{};ctx.r1.u64=sp;ctx.r13.u64=0x3002a000;ctx.lr=0x823898bc;
  const auto saved=ctx;unsigned old_invoked=invoked;original_sp=sp;
  const bool expected=sp==top||sp==top-256;
  check(VerifyNativeScaler(ctx,nullptr)==expected);
  check(freed&&std::memcmp(&ctx,&saved,sizeof(ctx))==0&&std::memcmp(stack_memory,before.data(),8192)==0);
  check(invoked-old_invoked==unsigned(expected));++cases;
 }
 writable=false;PPCContext ctx{};ctx.r1.u64=top;original_sp=top;unsigned before=invoked;
 check(!VerifyNativeScaler(ctx,nullptr)&&invoked==before&&ctx.r1.u64==top&&freed);++cases;
 std::printf("%u\n",cases);
 VirtualFree(stack_memory,0,MEM_RELEASE);
}
'''
(work/'test.cpp').write_text(cpp)
args=['C:/BuildTools/VC/Tools/Llvm/x64/bin/clang-cl.exe','/nologo','/std:c++20','/EHsc','/O2','/I'+str(root/'runtime'),'/I'+str(root/'game/ports/switch/graphics'),str(work/'test.cpp'),'/Fe:'+str(work/'test.exe')]
(work/'build.cmd').write_text('@echo off\ncd /d "%~dp0"\ncall "C:/BuildTools/VC/Auxiliary/Build/vcvars64.bat" >nul\n'+subprocess.list2cmdline(args)+'\n')
p=subprocess.run(['cmd.exe','/d','/c',str(work/'build.cmd')],capture_output=True,text=True);assert p.returncode==0,p.stdout+p.stderr
old=subprocess.run([str(work/'test.exe'),'old'],cwd=work,capture_output=True,text=True)
assert old.returncode&0xffffffff==0xc0000005,(old.returncode,old.stdout,old.stderr)
assert '70170054' in old.stdout
flag=work/'video540.flag';flag.unlink(missing_ok=True)
cases=int(subprocess.check_output([str(work/'test.exe')],cwd=work,text=True))
flag.write_text('540');cases+=int(subprocess.check_output([str(work/'test.exe')],cwd=work,text=True));flag.unlink()
r=dict(result='PASS',version='0.96.0',cases=cases,complete_production_preflight_executed=True,real_guard_page_used=True,hardware_fault_address_reproduced='70170054',old_fault_status='C0000005',modes_tested=[540,720],ppc_context_and_stack_restored=True,backchain_and_all_12_arguments_checked=True,invalid_frames_rejected_before_import=True,source_sha256=hashlib.sha256((root/'runtime/scaler_preflight.inc').read_bytes()).hexdigest(),switch_startup_verified=False)
(root/'reports/scaler-stack-host-0.96.json').write_text(json.dumps(r,indent=2));print(json.dumps(r,indent=2))
