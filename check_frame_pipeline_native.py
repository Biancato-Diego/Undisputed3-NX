"""Execute the production scheduler from the final linked AArch64 image."""
from pathlib import Path
import sys,struct,hashlib,json,random,argparse
parser=argparse.ArgumentParser();parser.add_argument('--version',default='0.101');version=parser.parse_args().version
root=Path(__file__).resolve().parent;sys.path.insert(0,str(root/'build/verification-python'))
from unicorn import Uc,UC_ARCH_ARM64,UC_MODE_ARM
from unicorn.arm64_const import *
elf=root/'build/kernel-core/kernel-probe.elf';data=elf.read_bytes()
shoff=struct.unpack_from('<Q',data,40)[0];size,count=struct.unpack_from('<HH',data,58)
sections=[struct.unpack_from('<IIQQQQIIQQ',data,shoff+i*size) for i in range(count)];matches=[]
for section in sections:
 if section[1]!=2:continue
 strings=sections[section[6]];names=data[strings[4]:strings[4]+strings[5]]
 for off in range(section[4],section[4]+section[5],section[9]):
  n,info,other,index,addr,length=struct.unpack_from('<IBBHQQ',data,off)
  if index and n:
   name=names[n:names.find(b'\0',n)].decode()
   if 'FramePipeline' in name and 'AfterDraw' in name:matches.append((name,addr,length))
assert len(matches)==1,matches
name,address,length=matches[0];uc=Uc(UC_ARCH_ARM64,UC_MODE_ARM)
phoff=struct.unpack_from('<Q',data,32)[0];size,count=struct.unpack_from('<HH',data,54)
for i in range(count):
 kind,permission,off,addr,physical,filesz,memsz,align=struct.unpack_from('<IIQQQQQQ',data,phoff+i*size)
 if kind==1:
  start=addr&~4095;end=(addr+memsz+4095)&~4095;uc.mem_map(start,end-start);uc.mem_write(addr,data[off:off+filesz])
buffer,stack,halt=0x300000000,0x400000000,0x500000000
uc.mem_map(buffer,4096);uc.mem_map(stack,65536);uc.mem_map(halt,4096)
uc.reg_write(UC_ARM64_REG_CPACR_EL1,3<<20)
rng=random.Random(101);cases=0
for i in range(12000):
 frame=rng.randrange(8);work=rng.randrange(16);total=rng.randrange(1<<32);draws=rng.choice([0,1,254,255]);splits=rng.randrange(5)
 current_frame=frame if i%3 else frame+1;current_work=work if i%5 else work+1;allowed=i%7!=0
 expected=[frame,work,total,draws,splits];result=False
 if frame!=current_frame:expected=[current_frame,current_work,total,0,0]
 if expected[1]!=current_work:expected[1]=current_work;expected[3]=0
 if allowed and expected[4]<4:
  expected[3]+=1
  if expected[3]==256:expected[3]=0;expected[4]+=1;expected[2]+=1;result=True
 blob=struct.pack('<QQQII',frame,work,total,draws,splits);uc.mem_write(buffer,b'\xA5'*16+blob+b'\x5A'*16)
 saved={r:0x8765432100000000+j for j,r in enumerate([UC_ARM64_REG_X19,UC_ARM64_REG_X20,UC_ARM64_REG_X21,UC_ARM64_REG_X22,UC_ARM64_REG_X23,UC_ARM64_REG_X24,UC_ARM64_REG_X25,UC_ARM64_REG_X26,UC_ARM64_REG_X27,UC_ARM64_REG_X28,UC_ARM64_REG_X29])}
 for r,v in saved.items():uc.reg_write(r,v)
 uc.reg_write(UC_ARM64_REG_SP,stack+65520);uc.reg_write(UC_ARM64_REG_X30,halt)
 for r,v in [(UC_ARM64_REG_X0,buffer+16),(UC_ARM64_REG_X1,current_frame),(UC_ARM64_REG_X2,current_work),(UC_ARM64_REG_X3,int(allowed))]:uc.reg_write(r,v)
 uc.emu_start(address,halt,count=1000)
 assert uc.reg_read(UC_ARM64_REG_PC)==halt and uc.reg_read(UC_ARM64_REG_W0)==int(result)
 assert uc.mem_read(buffer+16,32)==struct.pack('<QQQII',*expected)
 assert uc.mem_read(buffer,16)==b'\xA5'*16 and uc.mem_read(buffer+48,16)==b'\x5A'*16
 assert uc.reg_read(UC_ARM64_REG_SP)==stack+65520 and all(uc.reg_read(r)==v for r,v in saved.items())
 cases+=1
r=dict(result='PASS',version=version+'.0',cases=cases,symbol=name,actual_linked_aarch64_executed=True,elf_sha256=hashlib.sha256(data).hexdigest(),abi_and_canaries_preserved=True,hardware_fps_verified=False)
(root/('reports/frame-pipeline-native-'+version+'.json')).write_text(json.dumps(r,indent=2));print(json.dumps(r,indent=2))
