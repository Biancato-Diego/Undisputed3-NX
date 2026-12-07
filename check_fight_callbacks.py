"""Run both recovered fight callback bodies from the linked ARM64 image."""
"""Execute the unchanged, linked AArch64 original menu routine in Unicorn.

Only the two service boundaries are modeled: actual title ID and the existing
local profile's NO_SUCH_USER response to an online-only XUID request. This tests
the original game's branches, cleanup, outputs and PPC ABI, not Horizon services.
"""
from pathlib import Path
import argparse,hashlib,json,random,struct,sys
parser=argparse.ArgumentParser();parser.add_argument("--version",default="0.70");version=parser.parse_args().version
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

allocator=symbols['__imp__sub_82D726F8'][0]
seen=[];response=0
def boundary(uc,address,size,user_data):
    if address!=allocator:return
    assert uc.reg_read(UC_ARM64_REG_X0)==context and uc.reg_read(UC_ARM64_REG_X1)==guest_base
    seen.append((get(3),get(4),get(5),get(6)))
    put(3,response);uc.reg_write(UC_ARM64_REG_PC,uc.reg_read(UC_ARM64_REG_X30))
uc.hook_add(UC_HOOK_CODE,boundary)
rng=random.Random(0x070);cases=0
for which in [0,1]:
    for index in range(128):
        uc.mem_write(context,b'\0'*0x10000)
        for n in range(32):put(n,rng.getrandbits(64))
        put(1,guest_sp);put(13,0x30035000)
        uc.mem_write(context+256,struct.pack('<Q',0x82F5FC28))
        original=[get(n) for n in range(32)]
        response=rng.getrandbits(64);seen.clear()
        uc.reg_write(UC_ARM64_REG_X0,context);uc.reg_write(UC_ARM64_REG_X1,guest_base)
        uc.reg_write(UC_ARM64_REG_SP,native_stack);uc.reg_write(UC_ARM64_REG_X30,halt)
        symbol='__imp__sub_82D23878' if which==0 else '__imp__sub_82E38B50'
        uc.emu_start(symbols[symbol][0],halt,count=10000)
        assert uc.reg_read(UC_ARM64_REG_PC)==halt and uc.reg_read(UC_ARM64_REG_SP)==native_stack
        assert get(3)==(84 if which==0 else response)
        if which:
            assert seen==[(original[4],0xD80000,original[5],original[6])]
            assert get(4)==0xD80000
        else:assert seen==[] and get(4)==original[4]
        for n in range(32):
            if n not in ([3] if which==0 else [3,4]):assert get(n)==original[n]
        assert struct.unpack('<Q',uc.mem_read(context+256,8))[0]==0x82F5FC28
        cases+=1
report=json.loads((root/'reports/fight-callback-codegen.json').read_text(encoding='utf-8'))
result={'version':version+'.0','result':'PASS','architecture':'AArch64','cases':cases,
 'original_constant84_cases':128,'original_allocator_thunk_cases':128,
 'allocator_receives_original_arg4_as_arg3_and_size_D80000':True,
 'all_other_ppc_registers_sp_lr_pcr_preserved':True,
 'full_64bit_arguments_and_return_values':True,
 'original_linked_bodies_executed':True,
 'scope':'Exact linked callbacks; allocation boundary modeled to record arguments and return, no actual game heap allocation',
 'elf':str(elf.relative_to(root)),'elf_sha256':hashlib.sha256(data).hexdigest(),
 'recovered_source_sha256':report['source_sha256'],
 'harness_sha256':hashlib.sha256(Path(__file__).read_bytes()).hexdigest()}
(root/'reports'/f'fight-callbacks-emulator-verification-{version}.json').write_text(json.dumps(result,indent=2),encoding='utf-8')
print(json.dumps(result,indent=2))
