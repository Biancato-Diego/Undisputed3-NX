"""Run original engine sizing code plus production overrides from final ARM64 ELF.
Only the video query and zero-memory service boundaries are modeled.
"""
from pathlib import Path
loader=Path(__file__).with_name('check_portuguese_language.py').read_text(encoding='utf-8')
exec(compile(loader[:loader.index('\ngate=')],str(Path(__file__).with_name('check_portuguese_language.py')),'exec'),globals())
image=(root/'game/local-image/ufc3-image.bin').read_bytes()
uc.mem_map(guest_base+0x82000000,(len(image)+4095)&~4095);uc.mem_write(guest_base+0x82000000,image)
query=[addr for key,(addr,n) in symbols.items() if 'canvas' in key and '5Query' in key]
viewport=[addr for key,(addr,n) in symbols.items() if 'canvas' in key and '8Viewport' in key]
assert len(query)==len(viewport)==1
assert symbols['sub_8273AAA8'][0]!=symbols['__imp__sub_8273AAA8'][0]
assert symbols['sub_82748AE8'][0]!=symbols['__imp__sub_82748AE8'][0]
mode_low=False;calls=0
def boundary(uc,address,size,user_data):
 global calls
 if address==symbols['__imp__XGetVideoMode'][0]:
  w,h=(960,540) if mode_low else (1280,720)
  uc.mem_write(guest_base+get(3),struct.pack('>12I',w,h,0,1,1,0x42700000,1,0x4a,1,0,0,0));calls+=1
 elif address==symbols['sub_827A4850'][0]:
  uc.mem_write(guest_base+get(3),b'\0'*get(4))
 else:return
 uc.reg_write(UC_ARM64_REG_PC,uc.reg_read(UC_ARM64_REG_X30))
uc.hook_add(UC_HOOK_CODE,boundary)
def original(name,arg):
 uc.mem_write(context,b'\0'*0x4000);put(1,guest_sp);put(3,arg)
 saved={i:0x1234567800000000+i for i in range(14,32)}
 for i,v in saved.items():put(i,v)
 uc.mem_write(context+256,struct.pack('<Q',0x82123450))
 uc.reg_write(UC_ARM64_REG_SP,native_stack-16);uc.reg_write(UC_ARM64_REG_X30,halt)
 uc.reg_write(UC_ARM64_REG_X0,context);uc.reg_write(UC_ARM64_REG_X1,guest_base)
 uc.emu_start(symbols[name][0],halt,count=100000)
 assert uc.reg_read(UC_ARM64_REG_PC)==halt and get(1)==guest_sp
 assert all(get(i)==v for i,v in saved.items())
def helper(addr,*args):
 uc.reg_write(UC_ARM64_REG_SP,native_stack-16);uc.reg_write(UC_ARM64_REG_X30,halt)
 for i,arg in enumerate(args):uc.reg_write(UC_ARM64_REG_X0+i,arg)
 uc.emu_start(addr,halt,count=10000);assert uc.reg_read(UC_ARM64_REG_PC)==halt
 return uc.reg_read(UC_ARM64_REG_W0)!=0
cases=0;screen=0x2000;global_address=uint=((-31939<<16)-32584)&0xffffffff
for mode_low in (False,True):
 for low in (False,True):
  for it in range(64):
   uc.mem_write(guest_base+screen-16,b'\xA5'*64)
   original('__imp__sub_8273AAA8',screen)
   before=bytes(uc.mem_read(guest_base+screen,20));words=struct.unpack('>5I',before)
   assert words[:2]==(1280,720) # Reproduce why the old export-only request did not work.
   assert words[2:4]==((960,540) if mode_low else (1280,720))
   assert helper(query[0],guest_base+screen,low)==low
   expected=(struct.pack('>2I',960,540)+before[8:]) if low else before
   assert uc.mem_read(guest_base+screen,20)==expected
   assert uc.mem_read(guest_base+screen-16,16)==b'\xA5'*16 and uc.mem_read(guest_base+screen+20,16)==b'\xA5'*16
   # Once adjusted, repeat calls must leave the result unchanged.
   assert not helper(query[0],guest_base+screen,low)
   cases+=1
for low in (False,True):
 for mode in (0,1,4,8,16,32,64,65,128,256):
  uc.mem_write(guest_base+global_address,b'\xA5'*80)
  original('__imp__sub_82748AE8',mode)
  before=bytes(uc.mem_read(guest_base+global_address,80))
  assert helper(viewport[0],guest_base+global_address,mode,low)==(low and mode==64)
  expected=bytearray(before)
  if low and mode==64:expected[44:56]=struct.pack('>3I',270,960,540)
  assert uc.mem_read(guest_base+global_address,80)==bytes(expected);cases+=1
 # Reject every mutated engine sizing field.
 for offset,value in ((44,360),(48,1280),(52,720)):
  for bit in range(32):
   blob=bytearray(80);blob[44:56]=struct.pack('>3I',360,1280,720);blob[offset:offset+4]=struct.pack('>I',value^(1<<bit))
   uc.mem_write(guest_base+global_address,bytes(blob));assert not helper(viewport[0],guest_base+global_address,64,low)
   assert uc.mem_read(guest_base+global_address,80)==bytes(blob);cases+=1
r=dict(result='PASS',version=version+'.0',cases=cases,actual_linked_aarch64_executed=True,original_hardcoded_720_reproduced=True,engine_backbuffer_request_540_verified=True,engine_viewport_540_verified=True,strong_hooks_override_only_two_original_aliases=True,original_bodies_preserved=True,other_modes_and_fields_preserved=True,video_and_memzero_service_boundaries_modeled=True,actual_switch_render_size_verified=False,elf_sha256=hashlib.sha256(data).hexdigest())
(root/('reports/internal-canvas-native-'+version+'.json')).write_text(json.dumps(r,indent=2));print(json.dumps(r,indent=2))
