"""Execute final linked full-range hash, mutate every byte, compare ABI and cost."""
from pathlib import Path
loader=Path(__file__).with_name('check_portuguese_language.py').read_text(encoding='utf-8')
exec(compile(loader[:loader.index('\ngate=')],str(Path(__file__).with_name('check_portuguese_language.py')),'exec'),globals())
full=next(a for n,(a,s) in symbols.items() if 'geometry8FullHash' in n)
phase=next(a for n,(a,s) in symbols.items() if 'AlmacenGeometria7Huellas' in n)
import xxhash
def reference_hash(raw):
 if len(raw)<512:return xxhash.xxh3_64_intdigest(raw)
 poly=(1<<64)|0x42F0E1EBA9EA3693;mask=(1<<64)-1;residue=0
 for at in range(0,len(raw),16):
  block=raw[at:at+16].ljust(16,b'\0');lo=int.from_bytes(block[:8],'little');hi=int.from_bytes(block[8:],'little')
  if at==0:lo^=0x554643332d4e5800
  residue=(residue<<128)^lo^(hi<<64)
  while residue.bit_length()>64:residue^=poly<<(residue.bit_length()-65)
 h=residue^((len(raw)*0x9E3779B97F4A7C15)&mask)
 h=(h*0xFF51AFD7ED558CCD)&mask;h^=h>>33
 h=(h*0xC4CEB9FE1A85EC53)&mask;h^=h>>33
 return h
buffer=0x600000000;uc.mem_map(buffer,0x30000);scratch=buffer+0x20000
rng=random.Random(108);cases=0
saved={r:0x1234567800000000+i for i,r in enumerate((UC_ARM64_REG_X19,UC_ARM64_REG_X20,UC_ARM64_REG_X21,UC_ARM64_REG_X22,UC_ARM64_REG_X23,UC_ARM64_REG_X24,UC_ARM64_REG_X25,UC_ARM64_REG_X26,UC_ARM64_REG_X27,UC_ARM64_REG_X28,UC_ARM64_REG_X29))}
def run(address,p,n):
 for r,v in saved.items():uc.reg_write(r,v)
 for r,v in ((UC_ARM64_REG_X0,p),(UC_ARM64_REG_X1,n),(UC_ARM64_REG_X2,scratch),(UC_ARM64_REG_SP,native_stack-16),(UC_ARM64_REG_X30,halt)):uc.reg_write(r,v)
 uc.emu_start(address,halt,count=1000000)
 assert uc.reg_read(UC_ARM64_REG_PC)==halt
 assert uc.reg_read(UC_ARM64_REG_SP)==native_stack-16
 assert all(uc.reg_read(r)==v for r,v in saved.items())
 return uc.reg_read(UC_ARM64_REG_X0)
raw=rng.randbytes(0x10040);uc.mem_write(buffer,raw)
for n in (*range(512,576),0,1,2,3,4,7,8,15,16,17,31,32,63,64,65,127,128,129,239,240,241,511,512,513,1023,1024,1025,4096,16384,65536):
 for alignment in range(16):
  assert run(full,buffer+alignment,n)==reference_hash(raw[alignment:alignment+n])
  cases+=1
# Every byte of a multi-stripe range, including all eight former phases.
n=1537;baseline=run(full,buffer+3,n)
for i in range(n):
 uc.mem_write(buffer+3+i,bytes([raw[3+i]^0x80]))
 actual=run(full,buffer+3,n)
 assert actual!=baseline and actual==reference_hash(bytes(uc.mem_read(buffer+3,n)))
 uc.mem_write(buffer+3+i,raw[3+i:4+i]);cases+=1
assert bytes(uc.mem_read(buffer,len(raw)))==raw
counter=[0]
def count(*args):counter[0]+=1
uc.ctl_remove_cache(0,halt);hook=uc.hook_add(UC_HOOK_CODE,count);instructions={}
for n in (1024,4096,16384,65536):
 row={}
 for label,address in (('bulk',full),('phase',phase)):
  counter[0]=0;run(address,buffer,n);row[label]=counter[0]
 assert row['bulk']<row['phase'],row
 instructions[str(n)]=row
uc.hook_del(hook)
source=root/'game/ports/switch/graphics/geometria.cpp'
old_scope={'__file__':__file__,'__name__':'__main__'}
old_loader=loader[:loader.index('\ngate=')].replace("elf=root/'build/kernel-core/kernel-probe.elf'","elf=root/'build/startup-symbols-0.109/kernel-probe.elf'")
exec(compile(old_loader,'prior_geometry_loader','exec'),old_scope)
old_uc=old_scope['uc'];old_full=next(a for n,(a,s) in old_scope['symbols'].items() if 'geometry8FullHash' in n)
old_uc.mem_map(buffer,0x30000);old_uc.mem_write(buffer,raw);old_counter=[0]
def old_tick(*a):old_counter[0]+=1
old_uc.ctl_remove_cache(0,halt);old_hook=old_uc.hook_add(UC_HOOK_CODE,old_tick)
for n in (1024,4096,16384,65536):
 old_counter[0]=0
 for reg,value in ((UC_ARM64_REG_X0,buffer),(UC_ARM64_REG_X1,n),(UC_ARM64_REG_X30,halt),(UC_ARM64_REG_SP,old_scope['native_stack']-16)):old_uc.reg_write(reg,value)
 old_uc.emu_start(old_full,halt,count=1000000)
 assert old_uc.reg_read(UC_ARM64_REG_PC)==halt
 instructions[str(n)]['prior_xxh3']=old_counter[0]
 assert instructions[str(n)]['bulk']<old_counter[0]
old_uc.hook_del(old_hook)
report=dict(result='PASS',version=version+'.0',cases=cases,actual_linked_aarch64_executed=True,
 full_range_mutations_detected=True,unaligned_and_hash_boundaries_checked=True,source_and_abi_preserved=True,
 short_ranges_match_xxh3=True,large_ranges_match_independent_crc64_reference=True,instructions=instructions,source_sha256=hashlib.sha256(source.read_bytes()).hexdigest(),
 pmull_header_sha256=hashlib.sha256((root/'game/ports/switch/graphics/geometry_pmull.inc').read_bytes()).hexdigest(),
 prior_0_109_elf_sha256=hashlib.sha256(old_scope['data']).hexdigest(),
 elf_sha256=hashlib.sha256(data).hexdigest(),hardware_fps_measured=False,battery_savings_measured=False)
(root/('reports/geometry-hash-native-'+version+'.json')).write_text(json.dumps(report,indent=2));print(json.dumps(report,indent=2))
