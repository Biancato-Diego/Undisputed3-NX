"""Execute the unchanged, linked AArch64 original menu routine in Unicorn.

Only the two service boundaries are modeled: actual title ID and the existing
local profile's NO_SUCH_USER response to an online-only XUID request. This tests
the original game's branches, cleanup, outputs and PPC ABI, not Horizon services.
"""
from pathlib import Path
import argparse,hashlib,json,random,struct,sys
parser=argparse.ArgumentParser();parser.add_argument('--version',default='0.68');version=parser.parse_args().version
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
events=[]
query=symbols['__imp__XNetLogonGetTitleID'][0]
xuid=symbols['__imp__XamUserGetXUID'][0]
def boundary(uc,address,size,user_data):
    if address==query:
        assert uc.reg_read(UC_ARM64_REG_X0)==context
        assert get(3)==9
        events.append('title_id');put(3,0x5451087D)
    elif address==xuid:
        assert uc.reg_read(UC_ARM64_REG_X0)==context
        assert get(3)<4 and get(4)==2
        events.append('online_xuid_unavailable')
        uc.mem_write(guest_base+(get(5)&0xFFFFFFFF),b'\0'*8)
        put(3,0xFFFFFFFF80070525)
    else:return
    uc.reg_write(UC_ARM64_REG_PC,uc.reg_read(UC_ARM64_REG_X30))
uc.hook_add(UC_HOOK_CODE,boundary)
rng=random.Random(0x068);cases=0
for user in [0,1,3,4]:
    for records in [0,1,64,100,101]:
        for output_present in [False,True]:
            uc.mem_write(context,b'\0'*0x10000)
            for n in range(32):put(n,rng.getrandbits(64))
            put(1,guest_sp);put(13,0x301F0000)
            put(3,user);put(4,2);put(5,0x40000000);put(6,records)
            put(7,outputs);put(8,outputs+4 if output_present else 0)
            uc.mem_write(context+256,struct.pack('<Q',0x82F5FC28))
            preserved=bytes(uc.mem_read(context+14*8,18*8));pcr=get(13)
            uc.mem_write(guest_base+outputs,b'\xA5'*64)
            uc.mem_write(guest_base+0x70000000,b'\xA5'*0x10000)
            events.clear();uc.reg_write(UC_ARM64_REG_X0,context);uc.reg_write(UC_ARM64_REG_X1,guest_base)
            uc.reg_write(UC_ARM64_REG_SP,native_stack);uc.reg_write(UC_ARM64_REG_X30,halt)
            uc.emu_start(symbols['__imp__sub_823CE7A8'][0],halt,count=20000)
            assert uc.reg_read(UC_ARM64_REG_PC)==halt and uc.reg_read(UC_ARM64_REG_SP)==native_stack
            online_check=user<4 and 1<=records<=100 and output_present
            assert get(3)&0xFFFFFFFF==(1317 if online_check else 87),(user,records,output_present,hex(get(3)))
            assert events==(['title_id','online_xuid_unavailable'] if online_check else ['title_id'])
            assert bytes(uc.mem_read(context+14*8,18*8))==preserved
            assert get(1)==guest_sp and get(13)==pcr and struct.unpack('<Q',uc.mem_read(context+256,8))[0]==0x82F5FC28
            assert bytes(uc.mem_read(guest_base+outputs,64))==b'\xA5'*64
            cases+=1
result={'version':version+'.0','result':'PASS','architecture':'AArch64',
 'original_function':'sub_823CE7A8','cases':cases,'users':[0,1,3,4],
 'counts':[0,1,64,100,101],'null_and_nonnull_handle_outputs':True,
 'actual_original_game_cleanup_and_branches_executed':True,
 'callee_saved_ppc_regs_sp_lr_pcr_and_output_canaries_preserved':True,
 'service_boundaries_modeled':['title_id=5451087D','online-only XUID request returns existing local profile HRESULT80070525'],
 'scope':'Linked original game code; native services and Horizon are not emulated',
 'elf':str(elf.relative_to(root)),'elf_sha256':hashlib.sha256(data).hexdigest(),
 'harness_sha256':hashlib.sha256(Path(__file__).read_bytes()).hexdigest()}
(root/'reports'/f'offline-menu-path-emulator-verification-{version}.json').write_text(json.dumps(result,indent=2),encoding='utf-8')
print(json.dumps(result,indent=2))
