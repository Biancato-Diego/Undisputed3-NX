"""Execute the selected-mode validator from the actual linked AArch64 ELF."""
from pathlib import Path
import sys,struct,hashlib,json,argparse
parser=argparse.ArgumentParser();parser.add_argument("--version",default="0.95");args=parser.parse_args()
root=Path(__file__).resolve().parent
sys.path.insert(0,str(root/'build/verification-python'))
from unicorn import Uc,UC_ARCH_ARM64,UC_MODE_ARM
from unicorn.arm64_const import *
elf=root/'build/kernel-core/kernel-probe.elf';data=elf.read_bytes()
shoff=struct.unpack_from('<Q',data,40)[0];size,count=struct.unpack_from('<HH',data,58)
sections=[struct.unpack_from('<IIQQQQIIQQ',data,shoff+i*size) for i in range(count)]
matches=[]
for section in sections:
 if section[1]!=2:continue
 strings=sections[section[6]];names=data[strings[4]:strings[4]+strings[5]]
 for off in range(section[4],section[4]+section[5],section[9]):
  name,info,other,index,address,length=struct.unpack_from('<IBBHQQ',data,off)
  if index and name:
   key=names[name:names.find(b'\0',name)].decode()
   if 'video_check' in key and 'MatchesMode' in key:matches.append((key,address,length))
assert len(matches)==1,matches
name,address,length=matches[0];uc=Uc(UC_ARCH_ARM64,UC_MODE_ARM)
phoff=struct.unpack_from('<Q',data,32)[0];size,count=struct.unpack_from('<HH',data,54)
for i in range(count):
 kind,permission,off,addr,physical,filesz,memsz,align=struct.unpack_from('<IIQQQQQQ',data,phoff+i*size)
 if kind==1:
  start=addr&~4095;end=(addr+memsz+4095)&~4095;uc.mem_map(start,end-start);uc.mem_write(addr,data[off:off+filesz])
uc.reg_write(UC_ARM64_REG_CPACR_EL1,3<<20)
buffer,stack,halt=0x300000000,0x400000000,0x500000000
uc.mem_map(buffer,4096);uc.mem_map(stack,65536);uc.mem_map(halt,4096)
def run(words,low,expected):
 blob=struct.pack('>12I',*words);uc.mem_write(buffer,blob)
 uc.reg_write(UC_ARM64_REG_SP,stack+65536-16);uc.reg_write(UC_ARM64_REG_X30,halt)
 saved={reg:0x1234567800000000+i for i,reg in enumerate([UC_ARM64_REG_X19,UC_ARM64_REG_X20,UC_ARM64_REG_X21,UC_ARM64_REG_X22,UC_ARM64_REG_X23,UC_ARM64_REG_X24,UC_ARM64_REG_X25,UC_ARM64_REG_X26,UC_ARM64_REG_X27,UC_ARM64_REG_X28,UC_ARM64_REG_X29])}
 for reg,value in saved.items():uc.reg_write(reg,value)
 uc.reg_write(UC_ARM64_REG_X0,buffer);uc.reg_write(UC_ARM64_REG_X1,int(low))
 uc.emu_start(address,halt,count=10000)
 assert uc.reg_read(UC_ARM64_REG_PC)==halt
 assert uc.reg_read(UC_ARM64_REG_W0)==int(expected)
 assert uc.reg_read(UC_ARM64_REG_SP)==stack+65536-16
 assert all(uc.reg_read(reg)==v for reg,v in saved.items()) and uc.mem_read(buffer,48)==blob
cases=0
for low in [False,True]:
 words=[960 if low else 1280,540 if low else 720,0,1,1,0x42700000,1,0x4a,1,0,0,0]
 run(words,low,True);run(words,not low,False);cases+=2
 for i in range(12):
  for bit in range(32):
   changed=words.copy();changed[i]^=1<<bit;run(changed,low,False);cases+=1
r=dict(result='PASS',version=args.version+'.0',cases=cases,actual_linked_aarch64_executed=True,elf_sha256=hashlib.sha256(data).hexdigest(),symbol=name,code_sha256=hashlib.sha256(uc.mem_read(address,length)).hexdigest(),selected_540_and_720_verified=True,big_endian_fields_checked=True,abi_and_input_preserved=True,switch_startup_verified=False)
(root/('reports/video-preflight-native-'+args.version+'.json')).write_text(json.dumps(r,indent=2));print(json.dumps(r,indent=2))
