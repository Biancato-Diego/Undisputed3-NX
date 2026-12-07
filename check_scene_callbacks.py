"""Execute the exact linked ARM64 callbacks with controlled PPC memory/callees.

No game instructions are replaced. The existing heavy scene callee is a
boundary probe so the forwarding thunk can be checked without a live world.
Resource dispatch uses the actual generated lookup table macro and a mapped
probe callback. This does not emulate the full renderer or Horizon services.
"""
from pathlib import Path
import argparse,hashlib,json,random,struct,sys
parser=argparse.ArgumentParser();parser.add_argument("--version",default="0.69");version=parser.parse_args().version
root=Path(__file__).resolve().parent;sys.path.insert(0,str(root/'build/verification-python'))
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
        if index and name:symbols[names[name:names.find(b'\0',name)].decode('utf-8')]=(address,size)
uc=Uc(UC_ARCH_ARM64,UC_MODE_ARM)
phoff=struct.unpack_from('<Q',data,32)[0];entsize,count=struct.unpack_from('<HH',data,54)
for i in range(count):
    kind,permission,off,address,physical,filesz,memsz,align=struct.unpack_from('<IIQQQQQQ',data,phoff+i*entsize)
    if kind!=1:continue
    page=address&~4095;end=(address+memsz+4095)&~4095
    uc.mem_map(page,end-page);uc.mem_write(address,data[off:off+filesz])
uc.reg_write(UC_ARM64_REG_CPACR_EL1,3<<20)
base,context,stack,halt=0x100000000,0x200000000,0x300010000,0x400000000
object,key,arg4,arg6=0x2000,0x5000,0x6000,0x7000
uc.mem_map(base,0x10000);uc.mem_map(context,0x10000);uc.mem_map(stack-0x10000,0x10000)
guest_probe=0x8325CE00;native_probe=0x500000000
uc.mem_map(native_probe,4096);uc.mem_write(native_probe,bytes.fromhex('c0035fd6')) # ret
table_entry=base+0x82000000+0x1640000+(guest_probe-0x82220000)*2
uc.mem_map(table_entry&~4095,4096);uc.mem_write(table_entry,struct.pack('<Q',native_probe))
def regoff(n):return {3:0,0:8,1:16,2:24}.get(n,n*8)
def put(n,value):uc.mem_write(context+regoff(n),struct.pack('<Q',value&((1<<64)-1)))
def get(n):return struct.unpack('<Q',uc.mem_read(context+regoff(n),8))[0]
def be32(address,value):uc.mem_write(base+address,struct.pack('>I',value))
seen=[];response=0
scene_callee=symbols['__imp__sub_82DE5910'][0]
def boundary(uc,address,size,user_data):
    if address not in [scene_callee,native_probe]:return
    assert uc.reg_read(UC_ARM64_REG_X0)==context and uc.reg_read(UC_ARM64_REG_X1)==base
    seen.append({'kind':'scene' if address==scene_callee else 'resource','args':[get(n) for n in range(3,7)],
                 'ctr':struct.unpack('<Q',uc.mem_read(context+264,8))[0]})
    put(3,response);uc.reg_write(UC_ARM64_REG_PC,uc.reg_read(UC_ARM64_REG_X30))
uc.hook_add(UC_HOOK_CODE,boundary)
rng=random.Random(0x069)
def setup():
    uc.mem_write(context,b'\0'*0x10000)
    for n in range(32):put(n,rng.getrandbits(64))
    put(1,0x70008000);put(13,0x30218000);put(3,object);put(4,arg4);put(5,key);put(6,arg6)
    uc.mem_write(context+256,struct.pack('<Q',0x82F5FC28))
    seen.clear()
    return bytes(uc.mem_read(context+14*8,18*8))
def run(name,preserved):
    before=bytes(uc.mem_read(base,0x10000))
    uc.reg_write(UC_ARM64_REG_X0,context);uc.reg_write(UC_ARM64_REG_X1,base)
    uc.reg_write(UC_ARM64_REG_SP,stack);uc.reg_write(UC_ARM64_REG_X30,halt)
    uc.emu_start(symbols['__imp__'+name][0],halt,count=5000)
    assert uc.reg_read(UC_ARM64_REG_PC)==halt and uc.reg_read(UC_ARM64_REG_SP)==stack
    assert get(1)==0x70008000 and get(13)==0x30218000
    assert struct.unpack('<Q',uc.mem_read(context+256,8))[0]==0x82F5FC28
    assert bytes(uc.mem_read(context+14*8,18*8))==preserved
    assert bytes(uc.mem_read(base,0x10000))==before and get(3)==response
cases=0
for index in range(32):
    preserved=setup();response=rng.getrandbits(64)
    run('sub_82DE5C18',preserved)
    assert len(seen)==1 and seen[0]['kind']=='scene' and seen[0]['args']==[object,arg4,object+300,arg6]
    cases+=1
scene_cases=cases
uc.mem_write(base,b'\xA5'*0x10000)
for kind in range(256):be32(object+(kind+17)*16,0)
for kind in range(256):
    be32(object+(kind+17)*16,guest_probe);uc.mem_write(base+key+1,bytes([kind]))
    for value in [0,(1<<64)-1,0x80000000,0x123456789ABCDEF0]:
        preserved=setup();response=value
        run('sub_8305D1A0',preserved)
        assert len(seen)==1 and seen[0]=={'kind':'resource','args':[object,arg4,key,arg6],'ctr':guest_probe}
        cases+=1
    be32(object+(kind+17)*16,0)
report=json.loads((root/'reports/scene-callback-codegen.json').read_text(encoding='utf-8'))
result={'version':version+'.0','result':'PASS','architecture':'AArch64','cases':cases,
 'scene_forward_cases':scene_cases,'resource_comparator_cases':cases-scene_cases,
 'all_256_key_types_and_four_full_width_returns':True,
 'original_linked_bodies_executed':True,'scene_forwards_this_plus_300_as_arg5':True,
 'resource_actual_function_table_and_exact_arguments':True,
 'ppc_sp_lr_pcr_callee_saved_regs_and_memory_canaries':True,
 'scope':'Linked original callback bodies; controlled callees and memory, not live scene loading or GPU rasterization',
 'elf':str(elf.relative_to(root)),'elf_sha256':hashlib.sha256(data).hexdigest(),
 'recovered_source_sha256':report['source_sha256'],
 'harness_sha256':hashlib.sha256(Path(__file__).read_bytes()).hexdigest()}
(root/'reports'/f'scene-callbacks-emulator-verification-{version}.json').write_text(json.dumps(result,indent=2),encoding='utf-8')
print(json.dumps(result,indent=2))
