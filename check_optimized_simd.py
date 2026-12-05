"""Execute actual GCC/AArch64 shuffle code in a CPU emulator.

Checks compiler warnings against independent raw-bit expectations, without
claiming to run the Switch OS, full game, video decoder or measure FPS.
"""
from pathlib import Path
import ast,hashlib,json,random,struct,subprocess,sys
root=Path(__file__).resolve().parent
sys.path.insert(0,str(root/'build/verification-python'))
import unicorn
from unicorn import Uc,UC_ARCH_ARM64,UC_MODE_ARM
from unicorn.arm64_const import *
sdk=root/'external/rexglue-win/win-amd64/include'
out=root/'build/optimized-simd';out.mkdir(exist_ok=True)
cpp=out/'shuffles.cpp'
source='#include <simde/x86/avx.h>\n#include <cstring>\n'
for mask in range(256):
 source+=f'extern "C" void permute_{mask}(void* dst,const void* src) {{simde__m128 a;std::memcpy(&a,src,16);auto v=simde_mm_permute_ps(a,{mask});std::memcpy(dst,&v,16);}}\n'
 source+=f'extern "C" void insert_{mask}(void* dst,const void* src,const void* src2) {{simde__m128 a,b;std::memcpy(&a,src,16);std::memcpy(&b,src2,16);auto v=simde_mm_insert_ps(a,b,{mask});std::memcpy(dst,&v,16);}}\n'
cpp.write_text(source,encoding='utf-8')
elf=out/'shuffles.elf'
flags=['C:/devkitPro/devkitA64/bin/aarch64-none-elf-g++.exe','-std=gnu++23','-O2','-fno-strict-aliasing','-fwrapv','-ffp-contract=off',
 '-march=armv8-a+crc+crypto','-mtune=cortex-a57','-mtp=soft','-fPIE','-ffunction-sections','-fdata-sections',
 '-D__SWITCH__','-DNDEBUG','-isystem',str(sdk),'-nostdlib','-Wl,-Ttext=0x10000,-e,permute_0',str(cpp),'-o',str(elf)]
with (out/'compile.log').open('w',encoding='utf-8') as log:
 result=subprocess.run(flags,stdout=log,stderr=subprocess.STDOUT)
if result.returncode:raise SystemExit((out/'compile.log').read_text(encoding='utf-8',errors='replace'))
tree=ast.parse((root/'verify_linked_memory.py').read_text(encoding='utf-8'))
node=next(n for n in tree.body if isinstance(n,ast.ClassDef) and n.name=='Elf')
ns={'struct':struct};exec(compile(ast.Module(body=[node],type_ignores=[]),'verify_linked_memory.py','exec'),ns)
binary=ns['Elf'](elf);data=binary.data
uc=Uc(UC_ARCH_ARM64,UC_MODE_ARM);uc.mem_map(0,0x500000)
phoff=struct.unpack_from('<Q',data,32)[0];entsize,count=struct.unpack_from('<HH',data,54)
for i in range(count):
 kind,permission,offset,address,physical,filesz,memsz,align=struct.unpack_from('<IIQQQQQQ',data,phoff+i*entsize)
 if kind==1:uc.mem_write(address,data[offset:offset+filesz])
uc.reg_write(UC_ARM64_REG_CPACR_EL1,3<<20)
buf,stack,halt=0x300000,0x3F0000,0x400000
patterns=[[0,0,0,0],[1,2,4,8],[0x3F800000,0xC0000000,0x40400000,0x80000000],
 [0x7FC12345,0x7F812345,0xFFC98765,0xFFFFFFFF],[0x89ABCDEF,0x01234567,0xFEDCBA98,0x76543210]]
rng=random.Random(0x057B17)
patterns += [[rng.getrandbits(32) for _ in range(4)] for _ in range(32)]
cases=0
for p,a in enumerate(patterns):
 b=patterns[(p+1)%len(patterns)]
 for mask in range(256):
  for insert in (False,True):
   symbol=('insert_' if insert else 'permute_')+str(mask)
   address=binary.symbols[symbol][1]
   before=bytearray([0xA5])*512
   struct.pack_into('<4I',before,64,*a);struct.pack_into('<4I',before,128,*b)
   expected=bytearray(before)
   if insert:
    value=a.copy();value[(mask>>4)&3]=b[(mask>>6)&3]
    value=[0 if mask&(1<<i) else v for i,v in enumerate(value)]
   else:value=[a[(mask>>(2*i))&3] for i in range(4)]
   struct.pack_into('<4I',expected,256,*value)
   uc.mem_write(buf,bytes(before))
   uc.reg_write(UC_ARM64_REG_X0,buf+256);uc.reg_write(UC_ARM64_REG_X1,buf+64);uc.reg_write(UC_ARM64_REG_X2,buf+128)
   uc.reg_write(UC_ARM64_REG_X30,halt);uc.reg_write(UC_ARM64_REG_SP,stack)
   uc.emu_start(address,halt,count=1000)
   assert uc.reg_read(UC_ARM64_REG_PC)==halt and uc.reg_read(UC_ARM64_REG_SP)==stack,(symbol,p,'return')
   assert bytes(uc.mem_read(buf,512))==expected,(symbol,p,'raw bits or memory canaries')
   cases+=1
sha=lambda path:hashlib.sha256(path.read_bytes()).hexdigest()
header_hash=hashlib.sha256()
for header in sorted((sdk/'simde').rglob('*.h')):
 header_hash.update(header.relative_to(sdk).as_posix().encode());header_hash.update(header.read_bytes())
report={'result':'PASS','architecture':'AArch64','compiler_flags':flags,'immediate_masks_per_operation':256,
 'operations':2,'raw_patterns':len(patterns),'cases':cases,'all512_memory_bytes_checked':True,
 'sdk_simde_headers_sha256':header_hash.hexdigest(),'elf':elf.relative_to(root).as_posix(),'elf_sha256':sha(elf),
 'source_sha256':sha(cpp),'harness_sha256':sha(Path(__file__)),'emulator':'Unicorn '+unicorn.__version__,
 'scope':'Actual AArch64 GCC O2 machine code for SDK shuffle/insert, run in CPU emulator. No Horizon services, full game execution or performance benchmark.'}
(root/'reports/optimized-simd-emulator-verification-0.57.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
print(json.dumps({k:v for k,v in report.items() if k!='compiler_flags'},indent=2))
