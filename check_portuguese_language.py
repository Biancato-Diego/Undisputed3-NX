"""Verify the actual linked language query, initial setting and original PT assets."""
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

gate=[address for name,(address,size) in symbols.items() if '27RequireSupportedGuestImport' in name]
assert len(gate)==1
storage=symbols['_ZZ28FLAGS_user_language_storage_vE7storage'][0]
assert struct.unpack('<I',uc.mem_read(storage,4))[0]==9
seen=0
def boundary(uc,address,size,user_data):
    global seen
    if address!=gate[0]:return
    assert uc.reg_read(UC_ARM64_REG_X1)==context
    seen+=1;uc.reg_write(UC_ARM64_REG_PC,uc.reg_read(UC_ARM64_REG_X30))
uc.hook_add(UC_HOOK_CODE,boundary)
rng=random.Random(0x07009);cases=0
for language in [0,*range(1,14),0xFFFFFFFF]:
    uc.mem_write(storage,struct.pack('<I',language))
    uc.mem_write(context,b'\xA5'*0x10000)
    for n in range(32):put(n,rng.getrandbits(64))
    before=bytes(uc.mem_read(context,0x1000))
    uc.reg_write(UC_ARM64_REG_X0,context);uc.reg_write(UC_ARM64_REG_X1,guest_base)
    uc.reg_write(UC_ARM64_REG_SP,native_stack);uc.reg_write(UC_ARM64_REG_X30,halt)
    uc.emu_start(symbols['__imp__XGetLanguage'][0],halt,count=20000)
    assert uc.reg_read(UC_ARM64_REG_PC)==halt and uc.reg_read(UC_ARM64_REG_SP)==native_stack
    assert get(3)==(language if 1<=language<=12 else 1)
    assert bytes(uc.mem_read(context+8,0x1000-8))==before[8:]
    cases+=1
assert seen==cases
assets=json.loads((root/'reports/portuguese-original-assets-0.70.json').read_text(encoding='utf-8'))
directory=root/'private/game/DAT/ytx/PT'
assert assets['original_portuguese_text_files']==30
for record in assets['files']:
    path=directory/record['name']
    assert path.stat().st_size==record['bytes']
    assert hashlib.sha256(path.read_bytes()).hexdigest()==record['sha256']
for name,text in [('main_menu.ytx','MODO CARREIRA'),('exhibition.ytx','SELECIONAR LOCAL E JUIZ'),('exhibition.ytx','ÁRBITRO')]:
    assert text.encode('utf-16-be') in (directory/name).read_bytes()
result={'version':version+'.0','result':'PASS','architecture':'AArch64','cases':cases,
 'initial_linked_sdk_language_storage':9,'actual_linked_XGetLanguage_wrapper_and_setting_executed':True,
 'all_original_other_ppc_context_bytes_preserved':True,'out_of_range_language_falls_back_to_English':True,
 'portuguese_original_files_validated':30,'original_portuguese_menu_and_referee_strings_confirmed':True,
 'scope':'Actual linked ARM64 query and cvar storage; selection gate bypassed only. Original PT resources validated on PC; on-device text layout not confirmed.',
 'elf_sha256':hashlib.sha256(data).hexdigest(),
 'harness_sha256':hashlib.sha256(Path(__file__).read_bytes()).hexdigest()}
(root/'reports'/f'portuguese-language-emulator-verification-{version}.json').write_text(json.dumps(result,indent=2),encoding='utf-8')
print(json.dumps(result,indent=2))
