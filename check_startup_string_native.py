from pathlib import Path
import argparse,hashlib,json,random,struct,sys
parser=argparse.ArgumentParser();parser.add_argument("--version",default="0.129");version=parser.parse_args().version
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

import re
image_path=root/'game/local-image/ufc3-image.bin'
image=image_path.read_bytes();needle=b'AppMainThreadEvent\0'
expected_source=0x82000000+image.index(needle)
source=(root/'runtime/startup_probe_main.cpp').read_text()
configured=int(re.search(r'constexpr uint32_t original_source = (0x[0-9A-F]+);',source)[1],16)
assert configured==expected_source==0x820127B4

# Verify the actual preflight caller also embeds the correct retail address.
import subprocess
caller=next(name for name in symbols if 'VerifyStringInitializers' in name)
caller_code=subprocess.check_output(['C:/devkitPro/devkitA64/bin/aarch64-none-elf-objdump.exe','-d','--disassemble='+caller,str(elf)],text=True)
assert '#0x27b4' in caller_code and '#0x8201, lsl #16' in caller_code
assert '#0x28b4' not in caller_code

assert image[0x128B4:0x128B4+len(needle)]!=needle # reproduced 0.128 fault
base,context,stack,halt=0x100000000,0x200000000,0x300010000,0x400000000
uc.mem_map(base+0x82000000,(len(image)+4095)&~4095);uc.mem_write(base+0x82000000,image)
uc.mem_map(base+0x100000,0x4000);uc.mem_map(base+0x70000000,0x10000)
uc.mem_map(context,0x10000);uc.mem_map(stack-0x10000,0x10000)
def regoff(n):return {3:0,0:8,1:16,2:24}.get(n,n*8)
def put(n,value):uc.mem_write(context+regoff(n),struct.pack('<Q',value))
def get(n):return struct.unpack('<Q',uc.mem_read(context+regoff(n),8))[0]
ansi=symbols['__imp__RtlInitAnsiString'][0]
calls=[]
def boundary(uc,address,size,unused):
 if address!=ansi:return
 dest,src=get(3)&0xffffffff,get(4)&0xffffffff
 payload=bytes(uc.mem_read(base+src,1024));n=payload.index(0)
 uc.mem_write(base+dest,struct.pack('>HHI',min(n,65534),min(n+1,65535),src))
 calls.append((dest,src));uc.reg_write(UC_ARM64_REG_PC,uc.reg_read(UC_ARM64_REG_X30))
uc.hook_add(UC_HOOK_CODE,boundary)
rng=random.Random(0x129);cases=0
for i in range(128):
 uc.mem_write(context,bytes(0x10000))
 for n in range(32):put(n,rng.getrandbits(64))
 scratch=0x100000+(i%8)*128;descriptor=scratch+16;obj=scratch+64;sp=0x70008000
 put(1,sp);put(3,obj);put(4,descriptor);put(5,configured)
 saved={n:get(n) for n in [13,30,31]}
 uc.mem_write(context+256,struct.pack('<Q',0x823C7E68))
 before=b'\xa5'*128;uc.mem_write(base+scratch,before);calls.clear()
 uc.reg_write(UC_ARM64_REG_X0,context);uc.reg_write(UC_ARM64_REG_X1,base)
 uc.reg_write(UC_ARM64_REG_SP,stack);uc.reg_write(UC_ARM64_REG_X30,halt)
 uc.emu_start(symbols['__imp__sub_823C90F8'][0],halt,count=10000)
 expected=bytearray(before);expected[16:24]=struct.pack('>HHI',18,19,configured)
 expected[64:76]=struct.pack('>III',0xfffffffc,descriptor,128)
 assert bytes(uc.mem_read(base+scratch,128))==expected
 assert calls==[(descriptor,configured)] and get(3)==obj and get(1)==sp
 assert all(get(n)==v for n,v in saved.items())
 assert struct.unpack('<Q',uc.mem_read(context+256,8))[0]==0x823C7E68
 assert uc.reg_read(UC_ARM64_REG_PC)==halt and uc.reg_read(UC_ARM64_REG_SP)==stack
 assert bytes(uc.mem_read(base+configured,len(needle)))==needle
 cases+=1
r=dict(result='PASS',version=version+'.0',cases=cases,retail_address=hex(configured),bad_0128_address_rejected=True,linked_preflight_caller_address_verified=True,retail_image_verified=True,actual_linked_helper_executed=True,descriptor_object_canaries_and_ppc_abi_verified=True,ansi_import_boundary_modeled=True,horizon_execution=False,source_sha256=hashlib.sha256((root/'runtime/startup_probe_main.cpp').read_bytes()).hexdigest(),image_sha256=hashlib.sha256(image).hexdigest(),elf_sha256=hashlib.sha256(data).hexdigest())
(root/'reports'/('startup-string-native-'+version+'.json')).write_text(json.dumps(r,indent=2));print(json.dumps(r,indent=2))
