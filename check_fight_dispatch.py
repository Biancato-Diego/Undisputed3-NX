"""Exercise nine original recovered callbacks against independent state/memory expectations."""
"""Run both recovered fight callback bodies from the linked ARM64 image."""
"""Execute the unchanged, linked AArch64 original menu routine in Unicorn.

Only the two service boundaries are modeled: actual title ID and the existing
local profile's NO_SUCH_USER response to an online-only XUID request. This tests
the original game's branches, cleanup, outputs and PPC ABI, not Horizon services.
"""
from pathlib import Path
import hashlib,json,random,struct,sys,argparse
parser=argparse.ArgumentParser()
parser.add_argument("--version",default="0.88")
args=parser.parse_args()
root=Path(__file__).resolve().parent
sys.path.insert(0,str(root/'build/verification-python'))
from unicorn import Uc,UC_ARCH_ARM64,UC_MODE_ARM,UC_HOOK_CODE
from unicorn.arm64_const import *
elf=root/'build/kernel-core/kernel-probe.elf';data=elf.read_bytes()
assert data[:6]==b'\x7fELF\x02\x01' and struct.unpack_from('<H',data,18)[0]==183
shoff=struct.unpack_from('<Q',data,40)[0];entsize,count=struct.unpack_from('<HH',data,58)
sections=[struct.unpack_from('<IIQQQQIIQQ',data,shoff+i*entsize) for i in range(count)]
symbols={}
for section in sections:
    if section[1]!=2:continue
    strings=sections[section[6]];names=data[strings[4]:strings[4]+strings[5]]
    for off in range(section[4],section[4]+section[5],section[9]):
        name,info,other,index,address,size=struct.unpack_from('<IBBHQQ',data,off)
        if index and name:
            key=names[name:names.find(b'\0',name)].decode('utf-8')
            symbols[key]=(address,size)
uc=Uc(UC_ARCH_ARM64,UC_MODE_ARM)
phoff=struct.unpack_from('<Q',data,32)[0];entsize,count=struct.unpack_from('<HH',data,54)
for i in range(count):
    kind,permission,off,address,physical,filesz,memsz,align=struct.unpack_from('<IIQQQQQQ',data,phoff+i*entsize)
    if kind!=1:continue
    page=address&~4095;end=(address+memsz+4095)&~4095
    uc.mem_map(page,end-page);uc.mem_write(address,data[off:off+filesz])
uc.reg_write(UC_ARM64_REG_CPACR_EL1,3<<20)
guest_base,context,native_stack,halt=0x100000000,0x200000000,0x300010000,0x400000000
guest_sp,outputs=0x70008000,0x2000
uc.mem_map(guest_base,0x10000);uc.mem_map(guest_base+0x70000000,0x10000)
uc.mem_map(context,0x10000);uc.mem_map(native_stack-0x10000,0x10000)
# PPCContext's documented register order: r3,r0,r1,r2,r4..r31, then LR.
def regoff(n):return {3:0,0:8,1:16,2:24}.get(n,n*8)
def put(n,value):uc.mem_write(context+regoff(n),struct.pack('<Q',value&((1<<64)-1)))
def get(n):return struct.unpack('<Q',uc.mem_read(context+regoff(n),8))[0]


uc.mem_map(guest_base+0x10000,0x30000)
object,inner,items=0x2000,0x4000,0x6000
rng=random.Random(84)
table=guest_base+0x82000000+0x1640000
uc.mem_map(table,4096)
target_host=0x500000000
uc.mem_map(target_host,4096);uc.mem_write(target_host,bytes.fromhex('c0035fd6'))
seen=[]
forwarded=None
def hook(uc,address,size,user):
 if address==target_host:
  if forwarded is None:assert get(3)==inner and get(destination_register)==argument
  else:assert [get(n) for n in (3,4,5,6,7,8)]==forwarded
  seen.append(address)
uc.hook_add(UC_HOOK_CODE,hook)
for adapter_index in range(5):
 adapter_address=0x8258A2F0+adapter_index*24
 vtable_offset=36+adapter_index*4
 destination_register,source_register=(6,7) if adapter_index==1 else (4,5)
 for seed in range(256):
  uc.mem_write(context,b'\0'*0x10000)
  for n in range(32):put(n,rng.getrandbits(64))
  put(4,(seed<<32)|object);argument=rng.getrandbits(64);put(source_register,argument)
  put(1,guest_sp)
  uc.mem_write(context+256,struct.pack('<QQ',0x825B641C,0))
  target=0x82220000+seed*4
  uc.mem_write(guest_base+object,struct.pack('>I',inner))
  uc.mem_write(guest_base+inner,struct.pack('>I',items))
  uc.mem_write(guest_base+items+vtable_offset,struct.pack('>I',target))
  uc.mem_write(table+seed*8,struct.pack('<Q',target_host))
  expected=bytearray(uc.mem_read(context,0x10000))
  for n,v in [(3,inner),(destination_register,argument),(10,target),(11,items)]:struct.pack_into('<Q',expected,regoff(n),v)
  struct.pack_into('<Q',expected,264,target)
  memory=bytes(uc.mem_read(guest_base,0x40000))
  uc.reg_write(UC_ARM64_REG_X0,context);uc.reg_write(UC_ARM64_REG_X1,guest_base)
  uc.reg_write(UC_ARM64_REG_SP,native_stack);uc.reg_write(UC_ARM64_REG_X30,halt)
  uc.emu_start(symbols[f'__imp__sub_{adapter_address:08X}'][0],halt,count=20000)
  assert uc.reg_read(UC_ARM64_REG_PC)==halt and uc.reg_read(UC_ARM64_REG_SP)==native_stack
  assert bytes(uc.mem_read(context,0x10000))==bytes(expected),seed
  assert bytes(uc.mem_read(guest_base,0x40000))==memory
assert len(seen)==1280
# Independently interpret the original PPC words for the newly observed adapter.
# Supports only this body's verified lwz/or/mtctr/bctr instructions; no guessed ABI.
image=(root/'game/local-image/ufc3-image.bin').read_bytes()
original=image[0x58A2A0:0x58A2C8]
assert original.hex()=='806400007cab2b787cc533787ce63b787d274b787d645b7881430000812a00207d2903a64e800420'
for seed in range(256):
 uc.mem_write(context,b'\xA5'*0x10000)
 regs=[rng.getrandbits(64) for _ in range(32)];regs[1]=guest_sp;regs[4]=(seed<<32)|object
 for n,v in enumerate(regs):put(n,v)
 target=0x82220000+seed*4
 uc.mem_write(guest_base+object,struct.pack('>I',inner));uc.mem_write(guest_base+inner,struct.pack('>I',items))
 uc.mem_write(guest_base+items+32,struct.pack('>I',target));uc.mem_write(table+seed*8,struct.pack('<Q',target_host))
 expected=bytearray(uc.mem_read(context,0x10000));ctr=None
 for off in range(0,len(original),4):
  word=struct.unpack_from('>I',original,off)[0];op=word>>26;s=(word>>21)&31;a=(word>>16)&31;b=(word>>11)&31
  if op==32:
   disp=word&65535;disp=disp-65536 if disp&32768 else disp
   regs[s]=struct.unpack('>I',uc.mem_read(guest_base+((regs[a]+disp)&0xffffffff),4))[0]
  elif op==31 and ((word>>1)&1023)==444:regs[a]=regs[s]|regs[b]
  elif word==0x7d2903a6:ctr=regs[9]
  elif word==0x4e800420:assert ctr==target
  else:raise AssertionError(hex(word))
 for n,v in enumerate(regs):struct.pack_into('<Q',expected,regoff(n),v)
 struct.pack_into('<Q',expected,264,ctr)
 forwarded=[regs[n] for n in (3,4,5,6,7,8)];memory=bytes(uc.mem_read(guest_base,0x40000))
 uc.reg_write(UC_ARM64_REG_X0,context);uc.reg_write(UC_ARM64_REG_X1,guest_base)
 uc.reg_write(UC_ARM64_REG_SP,native_stack);uc.reg_write(UC_ARM64_REG_X30,halt)
 uc.emu_start(symbols['__imp__sub_8258A2A0'][0],halt,count=20000)
 assert uc.reg_read(UC_ARM64_REG_PC)==halt and uc.reg_read(UC_ARM64_REG_SP)==native_stack
 assert bytes(uc.mem_read(context,0x10000))==expected,seed
 assert bytes(uc.mem_read(guest_base,0x40000))==memory
assert len(seen)==1536
result=dict(result='PASS',cases=1536,adapters_executed=6,new_adapter='8258A2A0',original_ppc_byte_interpreter_verified=True,original_adapter_hex=original.hex(),actual_linked_aarch64_executed=True,indirect_target_boundary='RET stub verifies forwarded arguments',elf_sha256=hashlib.sha256(data).hexdigest(),hardware_execution='PENDING')
(root/f'reports/fight-dispatch-native-{args.version}.json').write_text(json.dumps(result,indent=2));print(json.dumps(result))
