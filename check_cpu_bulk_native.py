"""Compare actual linked native substitutions to immutable original PPC translations."""
from pathlib import Path
loader=Path(__file__).with_name('check_portuguese_language.py').read_text(encoding='utf-8')
exec(compile(loader[:loader.index('\ngate=')],str(Path(__file__).with_name('check_portuguese_language.py')),'exec'),globals())
uc.mem_map(guest_base+0x10000,0x90000)
rng=random.Random(105);initial=rng.randbytes(0x90000);cases=0
def run(name,d,s,n):
 uc.mem_write(guest_base+0x10000,initial);uc.mem_write(guest_base+guest_sp-512,b'\xA5'*512)
 uc.mem_write(context,b'\0'*0x4000);put(1,guest_sp);put(3,d);put(4,s);put(5,n)
 for i in range(14,32):put(i,0x1234567800000000+i)
 uc.mem_write(context+256,struct.pack('<Q',0x82123450))
 uc.reg_write(UC_ARM64_REG_SP,native_stack-16);uc.reg_write(UC_ARM64_REG_X30,halt)
 uc.reg_write(UC_ARM64_REG_X0,context);uc.reg_write(UC_ARM64_REG_X1,guest_base)
 uc.emu_start(symbols[name][0],halt,count=2000000)
 assert uc.reg_read(UC_ARM64_REG_PC)==halt and get(1)==guest_sp and get(3)==d
 assert uc.reg_read(UC_ARM64_REG_SP)==native_stack-16
 assert all(get(i)==0x1234567800000000+i for i in range(14,32))
 assert struct.unpack('<Q',uc.mem_read(context+256,8))[0]==0x82123450
 return bytes(uc.mem_read(guest_base+0x10000,0x90000))+bytes(uc.mem_read(guest_base+guest_sp-512,512))
sizes=[0,1,2,3,4,7,8,15,16,31,63,127,255,256,257,511,512,1023,1024,4095,4096,65535]
for address in ('82EFCAC0','82EFCA20'):
 for i in range(440):
  n=sizes[i%len(sizes)];d=0x50000+rng.randrange(32);s=(0x20000+rng.randrange(32)) if address=='82EFCAC0' else rng.getrandbits(32)
  expected=run('__imp__sub_'+address,d,s,n);actual=run('sub_'+address,d,s,n)
  assert actual==expected,(address,n,d,s);cases+=1
 # Overlapping memcpy must preserve the original routine's exact behavior.
 if address=='82EFCAC0':
  for offset in (-31,-8,-1,0,1,8,31):
   for n in (1,7,256,257,4096):
    expected=run('__imp__sub_'+address,0x30000+offset,0x30000,n)
    assert run('sub_'+address,0x30000+offset,0x30000,n)==expected;cases+=1
instructions={};counter=[0]
def count(*a):counter[0]+=1
hook=uc.hook_add(UC_HOOK_CODE,count)
uc.ctl_remove_cache(0,halt)
for address in ('82EFCAC0','82EFCA20'):
 row={}
 for label,prefix in [('original','__imp__sub_'),('native','sub_')]:
  counter[0]=0;run(prefix+address,0x50000,0x20000 if address=='82EFCAC0' else 0xAB,4096);row[label]=counter[0]
 assert row['native']<row['original'],(address,row)
 instructions[address]=row
uc.hook_del(hook)
r=dict(result='PASS',version=version+'.0',cases=cases,actual_linked_aarch64_executed=True,immutable_original_bodies_compared=True,guest_memory_and_redzone_exact=True,unaligned_and_overlap_cases_checked=True,return_value_nonvolatile_registers_stack_lr_preserved=True,instructions_per_4096_bytes=instructions,source_sha256=hashlib.sha256((root/'game/ports/switch/cpu_bulk_switch.inc').read_bytes()).hexdigest(),elf_sha256=hashlib.sha256(data).hexdigest(),hardware_fps_measured=False)
(root/('reports/cpu-bulk-native-'+version+'.json')).write_text(json.dumps(r,indent=2));print(json.dumps(r,indent=2))
