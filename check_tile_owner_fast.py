"""Compare exact tile ownership operations, including the linked NEON implementation."""
from pathlib import Path
import subprocess,json,hashlib,sys,struct,random
root=Path(__file__).resolve().parent;work=root/'build/tile-owner-098';work.mkdir(exist_ok=True)
cpp='''#include <array>
#include <cstdio>
#include <cstdlib>
#include <random>
#include <chrono>
#include "tile_owner_fast.inc"
using namespace ufc3::gpu::tiles;
bool oldforeign(const uint64_t*p,uint64_t key,unsigned base,uint64_t n){for(uint64_t i=0;i<n;++i)if(p[(base+i)%2048]&&p[(base+i)%2048]!=key)return true;return false;}
int main(){std::mt19937_64 rng(98);unsigned cases=0;
 std::array<uint64_t,2048> x,y;
 for(unsigned trial=0;trial<12000;++trial){
  uint64_t key=rng()|1;unsigned base=rng()%8192,n=rng()%8193;
  for(auto&v:x)v=trial%3==0?key:trial%3==1?0:rng()%4?key:rng();
  if(Foreign(x.data(),key,base,n)!=oldforeign(x.data(),key,base,n))std::abort();
  y=x;for(unsigned i=0;i<n;++i)y[(base+i)%2048]=key;
  Stamp(x.data(),key,base,n);if(x!=y)std::abort();++cases;
 }
 volatile bool sink=false;x.fill(42);
 const auto start=std::chrono::steady_clock::now();
 for(unsigned i=0;i<100000;++i)sink=oldforeign(x.data(),42,i&2047,1280);
 const auto middle=std::chrono::steady_clock::now();
 for(unsigned i=0;i<100000;++i)sink=Foreign(x.data(),42,i&2047,1280);
 const auto end=std::chrono::steady_clock::now();
 printf("%u %.3f %.3f\\n",cases,std::chrono::duration<double,std::milli>(middle-start).count(),std::chrono::duration<double,std::milli>(end-middle).count());
}
'''
(work/'host.cpp').write_text(cpp)
args=['C:/BuildTools/VC/Tools/Llvm/x64/bin/clang-cl.exe','/nologo','/std:c++20','/EHsc','/O2','/I'+str(root/'game/ports/switch/graphics'),str(work/'host.cpp'),'/Fe:'+str(work/'host.exe')]
(work/'build.cmd').write_text('@echo off\ncd /d "%~dp0"\ncall "C:/BuildTools/VC/Auxiliary/Build/vcvars64.bat" >nul\n'+subprocess.list2cmdline(args)+'\n')
p=subprocess.run(['cmd.exe','/d','/c',str(work/'build.cmd')],capture_output=True,text=True);assert p.returncode==0,p.stdout+p.stderr
parts=subprocess.check_output([str(work/'host.exe')],cwd=work,text=True).split();assert int(parts[0])==12000
(work/'native.cpp').write_text('''#include "tile_owner_fast.inc"
extern "C" uint32_t foreign_test(uint64_t*p,uint64_t key,uint32_t base,uint64_t n){return ufc3::gpu::tiles::Foreign(p,key,base,n);}
extern "C" uint32_t old_test(uint64_t*p,uint64_t key,uint32_t base,uint64_t n){for(uint64_t i=0;i<n;++i)if(p[(base+i)%2048]&&p[(base+i)%2048]!=key)return true;return false;}
extern "C" void stamp_test(uint64_t*p,uint64_t key,uint32_t base,uint64_t n){ufc3::gpu::tiles::Stamp(p,key,base,n);}
''')
cc='C:/devkitPro/devkitA64/bin/aarch64-none-elf-g++.exe'
subprocess.run([cc,'-O2','-std=c++20','-ffreestanding','-fno-exceptions','-fno-rtti','-march=armv8-a+simd','-I'+str(root/'game/ports/switch/graphics'),'-nostdlib','-Wl,-Ttext=0x100000','-Wl,-e,foreign_test',str(work/'native.cpp'),'-o',str(work/'native.elf')],check=True)
sys.path.insert(0,str(root/'build/verification-python'))
from unicorn import Uc,UC_ARCH_ARM64,UC_MODE_ARM
from unicorn.arm64_const import *
data=(work/'native.elf').read_bytes();uc=Uc(UC_ARCH_ARM64,UC_MODE_ARM)
off=struct.unpack_from('<Q',data,32)[0];size,count=struct.unpack_from('<HH',data,54)
for i in range(count):
 kind,perm,start,addr,physical,filesz,memsz,align=struct.unpack_from('<IIQQQQQQ',data,off+i*size)
 if kind==1:page=addr&~4095;end=(addr+memsz+4095)&~4095;uc.mem_map(page,end-page);uc.mem_write(addr,data[start:start+filesz])
symbols=subprocess.check_output(['C:/devkitPro/devkitA64/bin/aarch64-none-elf-nm.exe',str(work/'native.elf')],text=True)
addresses={l.split()[-1]:int(l.split()[0],16) for l in symbols.splitlines() if len(l.split())==3}
buffer,stack,halt=0x300000000,0x400000000,0x500000000
uc.mem_map(buffer,16384);uc.mem_map(stack,65536);uc.mem_map(halt,4096);uc.reg_write(UC_ARM64_REG_CPACR_EL1,3<<20)
rng=random.Random(98);native_cases=0
for case in range(512):
 key=rng.getrandbits(64)|1;base=rng.randrange(8192);n=rng.choice([0,1,2,127,1280,2047,2048,4096,8192]);values=[key if case%3==0 else 0 if case%3==1 else rng.choice([key,0,rng.getrandbits(64)]) for _ in range(2048)]
 uc.mem_write(buffer,struct.pack('<2048Q',*values));want=any(values[(base+i)%2048] not in (0,key) for i in range(n))
 for name in ['foreign_test','stamp_test']:
  uc.reg_write(UC_ARM64_REG_X0,buffer);uc.reg_write(UC_ARM64_REG_X1,key);uc.reg_write(UC_ARM64_REG_X2,base);uc.reg_write(UC_ARM64_REG_X3,n);uc.reg_write(UC_ARM64_REG_X30,halt);uc.reg_write(UC_ARM64_REG_SP,stack+65520)
  uc.emu_start(addresses[name],halt,count=100000);assert uc.reg_read(UC_ARM64_REG_PC)==halt
  if name=='foreign_test':assert uc.reg_read(UC_ARM64_REG_W0)==want and uc.mem_read(buffer,16384)==struct.pack('<2048Q',*values)
  else:
   for i in range(n):values[(base+i)%2048]=key
   assert uc.mem_read(buffer,16384)==struct.pack('<2048Q',*values)
  native_cases+=1
# Compare executed AArch64 instruction counts for the common empty/own case.
from unicorn import UC_HOOK_CODE
counts={}
uc.mem_write(buffer,struct.pack('<2048Q',*([42]*2048)))
for name in ['old_test','foreign_test']:
 count=[0]
 def hook(*unused):count[0]+=1
 token=uc.hook_add(UC_HOOK_CODE,hook)
 uc.ctl_flush_tb()
 uc.reg_write(UC_ARM64_REG_X0,buffer);uc.reg_write(UC_ARM64_REG_X1,42);uc.reg_write(UC_ARM64_REG_X2,0);uc.reg_write(UC_ARM64_REG_X3,1280);uc.reg_write(UC_ARM64_REG_X30,halt);uc.reg_write(UC_ARM64_REG_SP,stack+65520)
 uc.emu_start(addresses[name],halt,count=100000);assert uc.reg_read(UC_ARM64_REG_W0)==0
 counts[name]=count[0];uc.hook_del(token)
assert 0<counts['foreign_test']<counts['old_test'],counts
r=dict(result='PASS',host_cases=12000,native_cases=native_cases,actual_neon_executed=True,all2048_wrap_and_repeated_tiles_preserved=True,foreign_owner_detection_exact=True,stamp_result_exact=True,host_microbenchmark_ms={'old':float(parts[1]),'new':float(parts[2])},aarch64_instruction_counts=counts,instruction_count_is_not_hardware_timing=True,game_fps_verified=False,source_sha256=hashlib.sha256((root/'game/ports/switch/graphics/tile_owner_fast.inc').read_bytes()).hexdigest())
(root/'reports/tile-owner-fast-0.98.json').write_text(json.dumps(r,indent=2));print(json.dumps(r,indent=2))
