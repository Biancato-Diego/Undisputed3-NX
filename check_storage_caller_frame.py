"""Reproduce the observed guard fault, then run the production frame helper.

Runs actual GCC/AArch64 code in Unicorn with the hardware SP/FAR arrangement.
Does not execute Horizon services or the game.
"""
from pathlib import Path
import ast,hashlib,json,random,struct,subprocess,sys
root=Path(__file__).resolve().parent
sys.path.insert(0,str(root/'build/verification-python'))
import unicorn
from unicorn import Uc,UcError,UC_ARCH_ARM64,UC_MODE_ARM,UC_HOOK_MEM_INVALID,UC_ERR_READ_UNMAPPED
from unicorn.arm64_const import *
out=root/'build/storage-caller-frame';out.mkdir(exist_ok=True)
helper=root/'runtime/storage_caller_frame.inc';cpp=out/'frame.cpp'
source='''#include <array>
#include <cstdint>
#include <cstring>
extern "C" void* memcpy(void* a,const void* b,size_t n) noexcept {
 auto* d=static_cast<volatile uint8_t*>(a);auto* s=static_cast<const volatile uint8_t*>(b);
 for(size_t i=0;i<n;++i)d[i]=s[i];return a;
}
extern "C" void* memset(void* a,int c,size_t n) noexcept {
 auto* d=static_cast<volatile uint8_t*>(a);for(size_t i=0;i<n;++i)d[i]=uint8_t(c);return a;
}
'''+helper.read_text(encoding='utf-8')+'''
extern "C" uint32_t legacy_read(uint8_t* base,uint64_t sp) {
 return *reinterpret_cast<volatile uint32_t*>(base+sp+0x54);
}
extern "C" uint32_t exercise(uint8_t* base,uint64_t sp,uint32_t low,uint32_t high,uint32_t value,uint8_t* output) {
 StorageCallerFrame frame;
 if(!frame.Layout(sp,low,high))return 0;
 auto* bytes=base+frame.sp;frame.Enter(bytes,uint32_t(sp));frame.Ninth(bytes,value);
 std::memcpy(output,bytes,StorageCallerFrame::kSize);
 std::memcpy(output+256,&frame.sp,4);
 frame.Restore(bytes);return 1;
}
'''
cpp.write_text(source,encoding='utf-8')
elf=out/'frame.elf'
flags=['C:/devkitPro/devkitA64/bin/aarch64-none-elf-g++.exe','-std=gnu++23','-O2',
 '-fno-strict-aliasing','-fwrapv','-ffp-contract=off','-march=armv8-a+crc+crypto','-mtune=cortex-a57',
 '-mtp=soft','-fPIE','-fno-exceptions','-fno-rtti','-nostdlib','-Wl,-Ttext=0x10000,-e,exercise',str(cpp),'-o',str(elf)]
result=subprocess.run(flags,capture_output=True,text=True)
if result.returncode:raise SystemExit(result.stdout+result.stderr)
tree=ast.parse((root/'verify_linked_memory.py').read_text(encoding='utf-8'))
node=next(n for n in tree.body if isinstance(n,ast.ClassDef) and n.name=='Elf')
ns={'struct':struct};exec(compile(ast.Module(body=[node],type_ignores=[]),'verify_linked_memory.py','exec'),ns)
binary=ns['Elf'](elf);data=binary.data
uc=Uc(UC_ARCH_ARM64,UC_MODE_ARM);uc.mem_map(0,0x100000)
phoff=struct.unpack_from('<Q',data,32)[0];entsize,count=struct.unpack_from('<HH',data,54)
for i in range(count):
 kind,permission,offset,address,physical,filesz,memsz,align=struct.unpack_from('<IIQQQQQQ',data,phoff+i*entsize)
 if kind==1:uc.mem_write(address,data[offset:offset+filesz])
uc.reg_write(UC_ARM64_REG_CPACR_EL1,3<<20)
base,sp,far=0x4B7008000,0x70170000,0x527178054
page=base+sp-4096;uc.mem_map(page,4096)
output,stack,halt=0x300000,0x500000,0x600000
uc.mem_map(output,4096);uc.mem_map(stack-0x10000,0x10000)
faults=[]
def invalid(uc,access,address,size,value,user):faults.append(address);return False
uc.hook_add(UC_HOOK_MEM_INVALID,invalid)
def run(name,args):
 for i,value in enumerate(args):uc.reg_write(UC_ARM64_REG_X0+i,value)
 uc.reg_write(UC_ARM64_REG_SP,stack);uc.reg_write(UC_ARM64_REG_X30,halt)
 uc.emu_start(binary.symbols[name][1],halt,count=20000)
 assert uc.reg_read(UC_ARM64_REG_PC)==halt and uc.reg_read(UC_ARM64_REG_SP)==stack
 return uc.reg_read(UC_ARM64_REG_X0)
try:run('legacy_read',[base,sp])
except UcError as e:assert e.errno==UC_ERR_READ_UNMAPPED
else:raise AssertionError('Old unreserved read must hit unmapped guard')
assert faults==[far],faults
faults.clear();rng=random.Random(0x059)
values=[0,1,0xFFFFFFFF,0x12345678]+[rng.getrandbits(32) for _ in range(28)]
cases=0
for used_sp in (sp,sp-16,sp-0x800,sp-0xF00):
 for value in values:
  before=bytes(rng.getrandbits(8) for _ in range(4096));uc.mem_write(page,before);uc.mem_write(output,b'\xA5'*512)
  assert run('exercise',[base,used_sp,sp-0x10000,sp,value,output])==1
  frame_sp=used_sp-256;offset=frame_sp-(sp-4096)
  expected=bytearray(before[offset:offset+256]);struct.pack_into('>I',expected,0,used_sp);struct.pack_into('>I',expected,84,value)
  assert bytes(uc.mem_read(output,256))==expected
  assert struct.unpack('<I',uc.mem_read(output+256,4))[0]==frame_sp
  assert bytes(uc.mem_read(page,4096))==before
  assert bytes(uc.mem_read(output+260,252))==b'\xA5'*252
  cases+=1
invalid_cases=[(0,0,sp),(255,0,sp),(sp-1,sp-0x10000,sp),
 (sp+16,sp-0x10000,sp),(0x170170000,0,0xFFFFFFFF),(sp,sp,sp),
 (sp,sp+16,sp),(sp,sp-256,sp)]
for bad,low,high in invalid_cases:
 uc.mem_write(output,b'\xA5'*512)
 assert run('exercise',[0xDEAD000000,bad,low,high,1,output])==0
 assert bytes(uc.mem_read(output,512))==b'\xA5'*512
assert not faults,faults
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
report={'result':'PASS','architecture':'AArch64','emulator':'Unicorn '+unicorn.__version__,
 'historical_original_sp':f'{sp:08X}','historical_fault_guest_address':f'{sp+84:08X}',
 'historical_fault_host_address':f'{far:016X}','old_unreserved_read_reproduced_guard_fault':True,
 'production_frame_bytes':256,'ninth_argument_offset':84,
 'new_frame_sp_at_observed_stack_top':f'{sp-256:08X}','new_arg9_at_observed_stack_top':f'{sp-256+84:08X}',
 'valid_byte_and_full_page_restore_cases':cases,'invalid_layout_cases':len(invalid_cases),
 'production_helper_sha256':sha(helper),'harness_sha256':sha(Path(__file__)),
 'elf':elf.relative_to(root).as_posix(),'elf_sha256':sha(elf),
 'scope':'Exact production frame helper in actual AArch64 code with an unmapped upper guard page. Native SDK heap checks and full storage operations remain separate Switch preflight.'}
(root/'reports/storage-caller-frame-emulator-verification-0.59.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
print(json.dumps(report,indent=2))
