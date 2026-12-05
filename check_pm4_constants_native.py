"""Execute the linked NEON PM4 constant writer against independent register semantics."""
from pathlib import Path
loader=Path(__file__).with_name('check_portuguese_language.py').read_text(encoding='utf-8')
exec(compile(loader[:loader.index('\ngate=')],str(Path(__file__).with_name('check_portuguese_language.py')),'exec'),globals())
matches=[(n,a) for n,(a,s) in symbols.items() if '3pm45WriteI' in n]
assert len(matches)==1,matches
name,address=matches[0];buffer=0x600000000;uc.mem_map(buffer,0x50000)
regs,source,cursor,generations=buffer,buffer+0x20000,buffer+0x40000,buffer+0x40080
rng=random.Random(103);cases=0
for case in range(1400):
 index=rng.choice([0,0x578,0x3fff,0x4000,0x43fc,0x43ff,0x4400,0x47fc,0x47ff,0x4800,0x48b0,0x48bf,0x48c0,0xffffffff])
 count=rng.choice([0,1,4,7,8,9,16,32,64,128,256,1024])
 mask=rng.choice([0,15,31,63,255,1023]);pos=rng.randrange(mask+1) if mask else rng.randrange(4)
 accepted=count>=8 and index>=0x4000 and index+count<=0x48c0
 raw=rng.randbytes(0x10000);values=[0x81234567]*0x5000
 oldgen=[rng.choice([0,1,(1<<64)-4,rng.getrandbits(64)]) for _ in range(3)];expected_gen=oldgen.copy()
 if accepted and case%3==0:
  for i in range(count):
   at=((pos+i)&mask) if mask else pos+i;values[index+i]=struct.unpack_from('>I',raw,at*4)[0]
 expected=values.copy()
 if accepted:
  for i in range(count):
   at=((pos+i)&mask) if mask else pos+i;v=struct.unpack_from('>I',raw,at*4)[0];j=index+i
   bank=0 if j<0x4400 else 1 if j<0x4800 else 2
   expected_gen[bank]=(expected_gen[bank]+(expected[j]!=v))&((1<<64)-1);expected[j]=v
 uc.mem_write(regs,struct.pack('<20480I',*values));uc.mem_write(source,raw)
 initial_cursor=struct.pack('<QIII',source if accepted else 0xbad,mask,pos,pos+count)+b'\xA5'*12
 uc.mem_write(cursor,initial_cursor);uc.mem_write(generations,struct.pack('<3Q',*oldgen))
 saved={r:0x1234567890000000+i for i,r in enumerate([UC_ARM64_REG_X19,UC_ARM64_REG_X20,UC_ARM64_REG_X21,UC_ARM64_REG_X22,UC_ARM64_REG_X23,UC_ARM64_REG_X24,UC_ARM64_REG_X25,UC_ARM64_REG_X26,UC_ARM64_REG_X27,UC_ARM64_REG_X28,UC_ARM64_REG_X29])}
 for r,v in saved.items():uc.reg_write(r,v)
 for i,v in enumerate([cursor,regs,generations,generations+8,generations+16,index,count]):uc.reg_write(UC_ARM64_REG_X0+i,v)
 uc.reg_write(UC_ARM64_REG_SP,native_stack-16);uc.reg_write(UC_ARM64_REG_X30,halt)
 uc.emu_start(address,halt,count=50000)
 assert uc.reg_read(UC_ARM64_REG_PC)==halt and bool(uc.reg_read(UC_ARM64_REG_W0))==accepted
 assert uc.mem_read(regs,0x14000)==struct.pack('<20480I',*expected)
 assert uc.mem_read(generations,24)==struct.pack('<3Q',*expected_gen)
 expected_pos=((pos+count)&mask) if accepted and mask else pos+count if accepted else pos
 expected_cursor=bytearray(initial_cursor);struct.pack_into('<I',expected_cursor,12,expected_pos)
 assert uc.mem_read(cursor,32)==bytes(expected_cursor) and uc.mem_read(source,0x10000)==raw
 assert uc.reg_read(UC_ARM64_REG_SP)==native_stack-16 and all(uc.reg_read(r)==v for r,v in saved.items())
 cases+=1
r=dict(result='PASS',version=version+'.0',cases=cases,symbol=name,actual_linked_aarch64_executed=True,all_register_values_and_generation_counts_exact=True,wrap_and_bank_boundaries_tested=True,rejected_ranges_untouched=True,source_and_abi_preserved=True,source_sha256=hashlib.sha256((root/'game/ports/switch/graphics/pm4_constant_block.inc').read_bytes()).hexdigest(),elf_sha256=hashlib.sha256(data).hexdigest(),game_fps_verified=False)
(root/('reports/pm4-constants-native-'+version+'.json')).write_text(json.dumps(r,indent=2));print(json.dumps(r,indent=2))
