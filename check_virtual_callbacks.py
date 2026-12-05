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
parser.add_argument("--version",default="0.72")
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
rng=random.Random(0x071);cases=0;per_function={}
def be32(address,value):uc.mem_write(guest_base+address,struct.pack('>I',value&0xFFFFFFFF))
def setup():
    uc.mem_write(context,b'\0'*0x10000)
    for n in range(32):put(n,rng.getrandbits(64))
    put(1,guest_sp);put(13,0x30035000);put(3,object)
    uc.mem_write(context+256,struct.pack('<Q',0x82F5FC28))
    uc.mem_write(guest_base,b'\xA5'*0x40000)
def run(name,expected_return,expected_memory):
    global cases
    preserved=[get(n) for n in range(14,32)];pcr=get(13)
    uc.reg_write(UC_ARM64_REG_X0,context);uc.reg_write(UC_ARM64_REG_X1,guest_base)
    uc.reg_write(UC_ARM64_REG_SP,native_stack);uc.reg_write(UC_ARM64_REG_X30,halt)
    uc.emu_start(symbols['__imp__'+name][0],halt,count=20000)
    assert uc.reg_read(UC_ARM64_REG_PC)==halt and uc.reg_read(UC_ARM64_REG_SP)==native_stack
    assert get(3)==expected_return,(name,hex(get(3)),hex(expected_return))
    assert get(1)==guest_sp and get(13)==pcr and [get(n) for n in range(14,32)]==preserved
    assert struct.unpack('<Q',uc.mem_read(context+256,8))[0]==0x82F5FC28
    assert bytes(uc.mem_read(guest_base,0x40000))==expected_memory,name
    cases+=1;per_function[name]=per_function.get(name,0)+1
for value in [0,1,0x80000000,0xFFFFFFFF]+[rng.getrandbits(32) for _ in range(252)]:
    setup();be32(object+4,inner);be32(inner+128,value)
    run('sub_82E82B40',value,bytes(uc.mem_read(guest_base,0x40000)))
for name,offset in [('sub_823DD7E8',364),('sub_823DD808',284)]:
    for _ in range(64):
        setup();address=rng.randrange(0,0x100000000);put(3,address)
        run(name,address+offset,bytes(uc.mem_read(guest_base,0x40000)))
for _ in range(64):
    setup();put(3,rng.getrandbits(64));run('sub_82A06710',13,bytes(uc.mem_read(guest_base,0x40000)))
for value in [0,1,0x80000000,0xFFFFFFFF]+[rng.getrandbits(32) for _ in range(124)]:
    setup();be32(object+26772,value)
    run('sub_82267960',int(value==0),bytes(uc.mem_read(guest_base,0x40000)))
for active in [0,1,0x80000000,0xFFFFFFFF]:
    for mode in [0,4,5,0xFFFFFFFF]:
        setup();be32(object+268,active);be32(object+280,mode)
        run('sub_82A9A8B0',int(active==0 or mode==5),bytes(uc.mem_read(guest_base,0x40000)))
for a in [0,1,0xFFFFFFFF]:
    for b in [0,1,0xFFFFFFFF]:
        for c in [0,1,0xFFFFFFFF]:
            setup();be32(object+224,a);be32(object+228,b);be32(object+232,c)
            run('sub_83119128',int(a!=0 and b==0 and c==0),bytes(uc.mem_read(guest_base,0x40000)))
for index in range(1,64):
    setup();be32(object+472,items);put(4,index)
    a,b=rng.getrandbits(32),rng.getrandbits(32);be32(items+(index-1)*4,a);be32(items+index*4,b)
    expected=bytearray(uc.mem_read(guest_base,0x40000))
    struct.pack_into('>II',expected,items+(index-1)*4,b,a)
    run('sub_82A03268',object,bytes(expected))
for _ in range(64):
    setup();value=rng.getrandbits(64);put(4,value)
    expected=bytearray(uc.mem_read(guest_base,0x40000));struct.pack_into('>I',expected,object+0x1A080,value&0xFFFFFFFF)
    run('sub_82220CA8',object,bytes(expected))
expected_counts={'sub_82E82B40':256,'sub_823DD7E8':64,'sub_823DD808':64,
 'sub_82A06710':64,'sub_82267960':128,'sub_82A9A8B0':16,
 'sub_83119128':27,'sub_82A03268':63,'sub_82220CA8':64}
assert per_function==expected_counts and cases==sum(expected_counts.values())==746
report=json.loads((root/'reports/virtual-callback-codegen.json').read_text(encoding='utf-8'))
result={'version':args.version+'.0','result':'PASS','architecture':'AArch64','cases':cases,
 'functions_executed':9,'per_function':per_function,
 'observed_nested_BE_getter_cases':256,
 'offset_getters_zero_predicate_state_predicates_indexed_swap_and_writer':True,
 'original_linked_bodies_executed':True,'service_boundaries_modeled':[],
 'sp_lr_pcr_callee_saved_regs_and_full_guest_memory_canaries':True,
 'scope':'Actual linked original leaf functions and branches in controlled guest memory, not full scene simulation or all36 callbacks dynamically exercised',
 'elf_sha256':hashlib.sha256(data).hexdigest(),'recovered_source_sha256':report['source_sha256'],
 'harness_sha256':hashlib.sha256(Path(__file__).read_bytes()).hexdigest()}
(root/f'reports/virtual-callbacks-emulator-verification-{args.version}.json').write_text(json.dumps(result,indent=2),encoding='utf-8')
print(json.dumps(result,indent=2))
