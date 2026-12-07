"""Run the linked ARM64/NEON constant planner; model driver write and memcpy."""
from pathlib import Path
loader=Path(__file__).with_name('check_portuguese_language.py').read_text()
exec(compile(loader[:loader.index('\ngate=')],str(Path(__file__).with_name('check_portuguese_language.py')),'exec'),globals())
matches=[(n,a) for n,(a,s) in symbols.items() if 'cpu_draw8PushRuns' in n]
assert len(matches)==1,matches
name,address=matches[0];buffer=0x600000000;uc.mem_map(buffer,0x20000)
current,shadow,closure,values=buffer,buffer+0x2000,buffer+0x4000,buffer+0x4100
driver=symbols['dkCmdBufPushConstants'][0];copy=symbols['memcpy'][0]
gpu=bytearray();calls=[];begin=end=0
def boundary(uc,pc,size,unused):
 if pc==driver:
  off=uc.reg_read(UC_ARM64_REG_W3);n=uc.reg_read(UC_ARM64_REG_W4);src=uc.reg_read(UC_ARM64_REG_X5)
  assert uc.reg_read(UC_ARM64_REG_X0)==17 and uc.reg_read(UC_ARM64_REG_X1)==23
  assert uc.reg_read(UC_ARM64_REG_W2)==4096
  assert begin<=off<off+n<=end and off%16==n%16==0
  gpu[off:off+n]=uc.mem_read(src,n);calls.append((off,n))
 elif pc==copy:
  dst=uc.reg_read(UC_ARM64_REG_X0);src=uc.reg_read(UC_ARM64_REG_X1);n=uc.reg_read(UC_ARM64_REG_X2)
  uc.mem_write(dst,bytes(uc.mem_read(src,n)))
 else:return
 uc.reg_write(UC_ARM64_REG_PC,uc.reg_read(UC_ARM64_REG_X30))
uc.hook_add(UC_HOOK_CODE,boundary)
rng=random.Random(130);cases=0
samples=[]
for case in range(1200):
 old=bytearray(rng.randbytes(4096));now=old.copy()
 for _ in range(case%100):now[rng.randrange(4096)]^=1<<rng.randrange(8)
 begin,end=sorted([rng.randrange(257)*16,rng.randrange(257)*16])
 samples.append((old,now,begin,end,False))
import re
trace=root/'reports/hardware-latest-0130/draws_c1.txt'
previous={};capture_old=capture_new=capture_blocks=capture_extra=0
for line in trace.open():
 if not line.startswith('  m '):continue
 for field in ['constants','vs-constants']:
  m=re.search(r'\b'+field+r'=([0-9A-F,]+)',line)
  if not m:continue
  words=[int(x,16) for x in m[1].split(',') if x];assert len(words)==1024
  now=bytearray(struct.pack('<1024I',*words))
  if field in previous:samples.append((previous[field],now,0,4096,True))
  previous[field]=now
for old,now,begin,end,from_capture in samples:
 uc.mem_write(current,bytes(now));uc.mem_write(shadow,bytes(old))
 uc.mem_write(closure,struct.pack('<4Q',values,values+8,values+16,values+24))
 uc.mem_write(values,struct.pack('<4Q',17,23,4096,0))
 gpu=old.copy();calls.clear()
 for reg,value in [(UC_ARM64_REG_X0,current),(UC_ARM64_REG_X1,shadow),(UC_ARM64_REG_X2,begin),(UC_ARM64_REG_X3,end),(UC_ARM64_REG_X4,closure),(UC_ARM64_REG_X30,halt),(UC_ARM64_REG_SP,native_stack)]:uc.reg_write(reg,value)
 saved={reg:rng.getrandbits(64) for reg in range(UC_ARM64_REG_X19,UC_ARM64_REG_X28+1)}
 # Unicorn register IDs X19..X28 are contiguous; preserve the native ABI.
 for reg,value in saved.items():uc.reg_write(reg,value)
 uc.emu_start(address,halt,count=100000)
 expected=old.copy();expected[begin:end]=now[begin:end]
 assert gpu==expected and bytes(uc.mem_read(shadow,4096))==expected
 assert bytes(uc.mem_read(current,4096))==now
 assert uc.reg_read(UC_ARM64_REG_PC)==halt and uc.reg_read(UC_ARM64_REG_SP)==native_stack
 assert all(uc.reg_read(reg)==value for reg,value in saved.items())
 assert struct.unpack('<Q',uc.mem_read(values+24,8))[0]==len(calls)
 assert uc.reg_read(UC_ARM64_REG_W0)==sum(n//16 for _,n in calls)
 if from_capture:
  changed=[old[i:i+16]!=now[i:i+16] for i in range(0,4096,16)]
  old_count=sum(v and (i==0 or not changed[i-1]) for i,v in enumerate(changed))
  assert len(calls)<=old_count
  capture_old+=old_count;capture_new+=len(calls);capture_blocks+=1
  capture_extra+=sum(n for _,n in calls)-sum(changed)*16
 cases+=1
r=dict(result='PASS',version=version+'.0',cases=cases,actual_linked_neon_executed=True,captured_constant_blocks=capture_blocks,capture_old_commands=capture_old,capture_new_commands=capture_new,capture_extra_bytes=capture_extra,capture_scope='Replay of captured full 4096-byte constant blocks, not measured per-frame commands or FPS',all_constant_bytes_and_native_abi_preserved=True,driver_writes_and_memcpy_modeled=True,hardware_fps_verified=False,elf_sha256=hashlib.sha256(data).hexdigest(),source_sha256=hashlib.sha256((root/'game/ports/switch/graphics/cpu_draw_cache.inc').read_bytes()).hexdigest())
(root/'reports'/('constant-runs-native-'+version+'.json')).write_text(json.dumps(r,indent=2));print(json.dumps(r,indent=2))
