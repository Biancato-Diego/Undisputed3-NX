from pathlib import Path
import subprocess,json,sys,struct,hashlib
root=Path.cwd();w=root/'build/stream-copy-086';w.mkdir(exist_ok=True)
(w/'copy.cpp').write_text('''#include "manual_vfetch.inc"
#include "instanced_fetch.inc"
extern "C" void* memcpy(void* d,const void* s,size_t n){auto*a=(uint8_t*)d;auto*b=(const uint8_t*)s;for(size_t i=0;i<n;++i)a[i]=b[i];return d;}
extern "C" void TestScalar(uint8_t*d,const uint8_t*s,uint32_t n,uint32_t e){for(uint32_t i=0;i<n;i+=4){auto word=ufc3::gpu::manual::ReadWord(s+i,e);std::memcpy(d+i,&word,4);}}
extern "C" void TestCopy(uint8_t*d,const uint8_t*s,uint32_t n,uint32_t e){ufc3::gpu::instance::CopyStream(d,s,n,e);}
''')
cc='C:/devkitPro/devkitA64/bin/aarch64-none-elf-g++.exe';elf=w/'copy.elf'
subprocess.run([cc,'-O2','-march=armv8-a','-fno-exceptions','-fno-rtti','-fno-tree-loop-distribute-patterns','-nostdlib','-nostartfiles','-I'+str(root/'game/ports/switch/graphics'),str(w/'copy.cpp'),'-Wl,-Ttext=0x10000,-e,TestCopy','-o',str(elf)],check=True)
sys.path.insert(0,str(root/'build/verification-python'))
from unicorn import Uc,UC_ARCH_ARM64,UC_MODE_ARM
from unicorn.arm64_const import *
b=elf.read_bytes();ph=struct.unpack_from('<Q',b,32)[0];es,cnt=struct.unpack_from('<HH',b,54);uc=Uc(UC_ARCH_ARM64,UC_MODE_ARM)
for i in range(cnt):
 k,fl,off,addr,pa,fs,ms,al=struct.unpack_from('<IIQQQQQQ',b,ph+i*es)
 if k==1:
  begin=addr&~4095;uc.mem_map(begin,((addr+ms+4095)&~4095)-begin);uc.mem_write(addr,b[off:off+fs])
uc.reg_write(UC_ARM64_REG_CPACR_EL1,3<<20)
entry=struct.unpack_from('<Q',b,24)[0];src,dst,stack,halt=0x1000000,0x2000000,0x3000000,0x4000000
for a in [src,dst]:uc.mem_map(a,0x20000)
uc.mem_map(stack,4096)
cases=0
for n in list(range(0,260,4))+[4096,65536]:
 for align in range(16):
  for e in range(4):
   data=bytes((i*37+align*11)&255 for i in range(n));before=b'\xa5'*(n+32)
   uc.mem_write(src+align,data);uc.mem_write(dst,before)
   for reg,val in [(UC_ARM64_REG_X0,dst+align),(UC_ARM64_REG_X1,src+align),(UC_ARM64_REG_X2,n),(UC_ARM64_REG_X3,e),(UC_ARM64_REG_SP,stack+4096),(UC_ARM64_REG_X30,halt)]:uc.reg_write(reg,val)
   uc.emu_start(entry,halt,count=2000000)
   mask=[0,1,3,2][e];expected=bytes(data[(i&~3)|((i&3)^mask)] for i in range(n));actual=bytes(uc.mem_read(dst,n+32))
   assert actual==before[:align]+expected+before[align+n:],(n,align,e)
   cases+=1
from unicorn import UC_HOOK_CODE
nm=subprocess.check_output(['C:/devkitPro/devkitA64/bin/aarch64-none-elf-nm.exe',str(elf)],text=True)
scalar=int(next(l.split()[0] for l in nm.splitlines() if l.endswith(' TestScalar')),16)
instructions=[0]
def count_instruction(uc,address,size,user):instructions[0]+=1
hook=uc.hook_add(UC_HOOK_CODE,count_instruction)
counts={}
for label,address in [('scalar',scalar),('vector',entry)]:
 for reg,val in [(UC_ARM64_REG_X0,dst),(UC_ARM64_REG_X1,src),(UC_ARM64_REG_X2,4096),(UC_ARM64_REG_X3,2),(UC_ARM64_REG_SP,stack+4096),(UC_ARM64_REG_X30,halt)]:uc.reg_write(reg,val)
 uc.ctl_remove_cache(0x10000,0x30000);instructions[0]=0;uc.emu_start(address,halt,count=1000000);counts[label]=instructions[0]
uc.hook_del(hook)
assert 0<counts['vector']<counts['scalar'],counts
print(counts)
asm=subprocess.check_output(['C:/devkitPro/devkitA64/bin/aarch64-none-elf-objdump.exe','-d',str(elf)],text=True);assert 'rev16\tv' in asm and 'rev32\tv' in asm; (w/'copy.asm').write_text(asm)
r=dict(result='PASS',cases=cases,actual_aarch64_simd_executed=True,all_four_endian_modes=True,unaligned_offsets=16,guard_bytes_preserved=True,elf_sha256=hashlib.sha256(b).hexdigest(),packet_sha256=hashlib.sha256((root/'game/ports/switch/graphics/instanced_fetch.inc').read_bytes()).hexdigest(),performance_on_switch_measured=False,aarch64_instructions_per_4096_bytes=counts)
(root/'reports/stream-copy-native-0.86.json').write_text(json.dumps(r,indent=2));print(json.dumps(r))



