"""Compare every short native memcpy size to immutable retail translation."""
from pathlib import Path
source=Path(__file__).with_name('check_cpu_bulk_native.py').read_text()
exec(compile(source[:source.index('\nsizes=')],str(Path(__file__).with_name('check_cpu_bulk_native.py')),'exec'),globals())
cases=0
for n in range(64,256):
 for alignment in [0,1,7,15]:
  d=0x50000+alignment;s=0x20000+((alignment*3)%16)
  expected=run('__imp__sub_82EFCAC0',d,s,n)
  assert run('sub_82EFCAC0',d,s,n)==expected,(n,alignment)
  cases+=1
for offset in [-31,-8,-1,0,1,8,31]:
 for n in [64,96,127,128,192,255]:
  expected=run('__imp__sub_82EFCAC0',0x30000+offset,0x30000,n)
  assert run('sub_82EFCAC0',0x30000+offset,0x30000,n)==expected
  cases+=1
counter=[0]
def count(*args):counter[0]+=1
hook=uc.hook_add(UC_HOOK_CODE,count);uc.ctl_remove_cache(0,halt)
instructions={}
for n in [64,96,128,192,255]:
 row={}
 for label,prefix in [('original','__imp__sub_'),('native','sub_')]:
  counter[0]=0;run(prefix+'82EFCAC0',0x50000,0x20000,n);row[label]=counter[0]
 assert row['native']<row['original'],(n,row)
 instructions[n]=row
uc.hook_del(hook)
# Unsafe physical alias windows and wrapping ranges must delegate untouched.
seen=[]
def fallback(uc,pc,size,unused):
 if pc!=symbols['__imp__sub_82EFCAC0'][0]:return
 seen.append((get(3),get(4),get(5)))
 uc.reg_write(UC_ARM64_REG_PC,uc.reg_read(UC_ARM64_REG_X30))
hook=uc.hook_add(UC_HOOK_CODE,fallback)
for d,s,n in [(0xa0001000,0xc0002000,64),(0xffffff80,0x20000,255),(0x50000,0xe0001000,128),(0x7effffe0,0x20000,64)]:
 seen.clear();run('sub_82EFCAC0',d,s,n);assert seen==[(d,s,n)];cases+=1
uc.hook_del(hook)
r=dict(result='PASS',version=version+'.0',cases=cases,all_sizes_64_through_255=True,unaligned_and_overlap_checked=True,physical_alias_and_wrap_fall_back=True,immutable_original_bytes_redzone_and_abi_equal=True,actual_linked_aarch64_executed=True,instruction_counts=instructions,source_sha256=hashlib.sha256((root/'game/ports/switch/cpu_bulk_switch.inc').read_bytes()).hexdigest(),elf_sha256=hashlib.sha256(data).hexdigest(),hardware_fps_gain_measured=False)
(root/'reports'/('short-copy-native-'+version+'.json')).write_text(json.dumps(r,indent=2));print(json.dumps(r,indent=2))
