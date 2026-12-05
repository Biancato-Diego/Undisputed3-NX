"""Run final AArch64 packed conversions against scalar and independent float values."""
from pathlib import Path
loader=Path(__file__).with_name('check_portuguese_language.py').read_text(encoding='utf-8')
exec(compile(loader[:loader.index('\ngate=')],str(Path(__file__).with_name('check_portuguese_language.py')),'exec'),globals())
vector=next(a for n,(a,s) in symbols.items() if '6packed7Convert' in n)
scalar=next(a for n,(a,s) in symbols.items() if '6packed6Scalar' in n)
buffer=0x600000000;uc.mem_map(buffer,0x100000)
descriptor=buffer+0x80000;destination=buffer+0x90000;rng=random.Random(109);cases=0
raw=rng.randbytes(0x80000);uc.mem_write(buffer,raw)
regs=(UC_ARM64_REG_X19,UC_ARM64_REG_X20,UC_ARM64_REG_X21,UC_ARM64_REG_X22,UC_ARM64_REG_X23,UC_ARM64_REG_X24,UC_ARM64_REG_X25,UC_ARM64_REG_X26,UC_ARM64_REG_X27,UC_ARM64_REG_X28,UC_ARM64_REG_X29)
saved={r:0x1234567800000000+i for i,r in enumerate(regs)}
def run(address,offset,stride,endian,sign,integer,count):
 uc.mem_write(descriptor,struct.pack('<Q5I',buffer+offset,stride,endian,sign,integer,count)+b'\0'*4)
 uc.mem_write(destination-16,b'\xA5'*(count*16+32))
 for r,v in saved.items():uc.reg_write(r,v)
 for r,v in ((UC_ARM64_REG_X0,descriptor),(UC_ARM64_REG_X1,destination),(UC_ARM64_REG_SP,native_stack-16),(UC_ARM64_REG_X30,halt)):uc.reg_write(r,v)
 uc.emu_start(address,halt,count=1000000)
 assert uc.reg_read(UC_ARM64_REG_PC)==halt and uc.reg_read(UC_ARM64_REG_SP)==native_stack-16
 assert all(uc.reg_read(r)==v for r,v in saved.items())
 assert uc.mem_read(destination-16,16)==b'\xA5'*16 and uc.mem_read(destination+count*16,16)==b'\xA5'*16
 return bytes(uc.mem_read(destination,count*16))
def expected(offset,stride,endian,sign,integer,count):
 out=bytearray()
 for i in range(count):
  word=raw[offset+i*stride:offset+i*stride+4]
  if endian==1:word=bytes([word[1],word[0],word[3],word[2]])
  elif endian==2:word=word[::-1]
  elif endian==3:word=word[2:]+word[:2]
  w=int.from_bytes(word,'little');values=[]
  for shift,width in ((0,10),(10,11),(21,11)):
   n=(w>>shift)&((1<<width)-1)
   if sign and n&(1<<(width-1)):n-=1<<width
   f=float(n) if integer else max(-1,float(n)/((1<<(width-1))-1)) if sign else float(n)/((1<<width)-1)
   values.append(f)
  out+=struct.pack('<4f',*values,1.)
 return bytes(out)
for endian in range(4):
 for sign in range(2):
  for integer in range(2):
   for stride in (0,4,12,32,64,252,1020):
    for count in (0,1,2,3,4,5,7,16,31,65,257):
     offset=rng.randrange(8)
     actual=run(vector,offset,stride,endian,sign,integer,count)
     assert actual==run(scalar,offset,stride,endian,sign,integer,count)==expected(offset,stride,endian,sign,integer,count),(stride,endian,sign,integer,count)
     cases+=1
assert bytes(uc.mem_read(buffer,len(raw)))==raw
# Exhaust each 10/11-bit component, including the negative clamp endpoints.
edge=b''.join(struct.pack('<I',(i&1023)|(i<<10)|((2047-i)<<21)) for i in range(2048))
raw=edge+raw[len(edge):];uc.mem_write(buffer,raw)
for endian in range(4):
 for sign in range(2):
  for integer in range(2):
   assert run(vector,0,4,endian,sign,integer,2048)==run(scalar,0,4,endian,sign,integer,2048)==expected(0,4,endian,sign,integer,2048)
   cases+=1
assert bytes(uc.mem_read(buffer,len(raw)))==raw
# Keys must separate every conversion-affecting field (including count when stride=0).
keys=set()
for count in (1,2,3,1024,1048576):
 for stride in range(0,1021,4):
  for flags in range(16):
   key=(1<<62)|flags|(stride<<4)|(count<<14)
   assert key not in keys and key>>63==0 and key>3;keys.add(key)
counter=[0]
def tick(*args):counter[0]+=1
uc.ctl_remove_cache(0,halt);hook=uc.hook_add(UC_HOOK_CODE,tick);instructions={}
for label,address in (('vector',vector),('scalar',scalar)):
 counter[0]=0;run(address,3,32,2,1,0,512);instructions[label]=counter[0]
uc.hook_del(hook);assert instructions['vector']<instructions['scalar']
t=(root/'game/ports/switch/graphics/dibujos.cpp').read_text()
assert 'vertices_expandidos' not in t and 'source.Mode(),origen.bytes,convert' in t
assert 'geometria_.Usar(stored.entrada,trabajo_)' in t and 'geometria_.Olvidar();' in t
report=dict(result='PASS',version=version+'.0',cases=cases,actual_linked_aarch64_executed=True,
 bit_exact_against_original_scalar_and_independent_reference=True,source_and_abi_and_output_canaries_preserved=True,
 key_cases=len(keys),all_numeric_endian_stride_and_tail_modes_checked=True,instructions=instructions,
 source_sha256=hashlib.sha256((root/'game/ports/switch/graphics/packed_vertices.inc').read_bytes()).hexdigest(),
 elf_sha256=hashlib.sha256(data).hexdigest(),gpu_lifetimes_hardware_tested=False,hardware_fps_measured=False)
(root/('reports/packed-vertices-native-'+version+'.json')).write_text(json.dumps(report,indent=2));print(json.dumps(report,indent=2))
