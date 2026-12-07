"""Execute linked ARM64 interval hooks and the original title command encoder.
Only the original Present body (at its entry) and encoder service boundaries
are modeled; the single-store original setter and interval branches run intact.
"""
from pathlib import Path
loader=Path(__file__).with_name('check_portuguese_language.py').read_text(encoding='utf-8')
exec(compile(loader[:loader.index('\ngate=')],str(Path(__file__).with_name('check_portuguese_language.py')),'exec'),globals())
uc.mem_map(guest_base+0x20000,0x80000)
uc.mem_map(guest_base+0x833C8000,0x1000)
uc.mem_write(guest_base+0x833C80C0,struct.pack('>I',60))
device=0x20000;slot=device+13872;command=0x50000
for name in ('sub_82376BB8','sub_8237BD60'):
 assert symbols[name][0]!=symbols['__imp__'+name][0]
vsync=symbols['_ZN4ufc33gpu7overlay5vsyncE'][0]
present_calls=0;encoded=[];model_encoder=False
def boundary(uc,address,size,user_data):
 global present_calls
 if address==symbols.get('Ufc3WaitForFrameLimit',(0,0))[0]:
  # Time/sleep service; its actual linked deadline policy has a separate native test.
  pass
 elif address in (symbols['__cxa_guard_acquire'][0],symbols['_ZN3rex12GetLoggerRawENS_13LogCategoryIdE'][0]):
  # Logging is a service boundary; disable its sink and category initialization.
  uc.reg_write(UC_ARM64_REG_X0,0)
 elif address==symbols['__imp__sub_8237BD60'][0]:
  present_calls+=1
 elif model_encoder and address in [symbols[n][0] for n in ('sub_82387880','sub_82380298','sub_82370460','sub_82370068')]:
  if address==symbols['sub_82370068'][0]:encoded.append(get(7))
  if address in [symbols[n][0] for n in ('sub_82370460','sub_82370068')]:put(3,command)
 else:return
 uc.reg_write(UC_ARM64_REG_PC,uc.reg_read(UC_ARM64_REG_X30))
uc.hook_add(UC_HOOK_CODE,boundary)
rng=random.Random(119);cases=0
def run(name,arg3,arg4):
 uc.mem_write(context,b'\xA5'*0x1000)
 for i in range(32):put(i,rng.getrandbits(64))
 put(1,guest_sp);put(3,arg3);put(4,arg4)
 before=bytes(uc.mem_read(context,0x1000))
 uc.reg_write(UC_ARM64_REG_SP,native_stack-16);uc.reg_write(UC_ARM64_REG_X30,halt)
 uc.reg_write(UC_ARM64_REG_X0,context);uc.reg_write(UC_ARM64_REG_X1,guest_base)
 try:uc.emu_start(symbols[name][0],halt,count=2000000)
 except Exception:
  pc=uc.reg_read(UC_ARM64_REG_PC);near=sorted((abs(pc-a),n,hex(a)) for n,(a,z) in symbols.items())[:4];print('STOP',name,hex(pc),near,flush=True);raise
 assert uc.reg_read(UC_ARM64_REG_PC)==halt
 assert uc.reg_read(UC_ARM64_REG_SP)==native_stack-16
 if name in ('sub_82376BB8','sub_8237BD60'):
  assert bytes(uc.mem_read(context,0x1000))==before,'PPC context changed'
def value():return struct.unpack('>I',uc.mem_read(guest_base+slot,4))[0]
for requested in (0,1,2,4,0x80000000):
 for enabled in (False,True):
  uc.mem_write(vsync,bytes([enabled]));uc.mem_write(guest_base+device,b'\x5A'*0x10000)
  original=0x1234567800000000|requested
  run('sub_82376BB8',device,original)
  want=requested if enabled else 0x80000000
  expected=bytearray(b'\x5A'*0x10000);struct.pack_into('>I',expected,13872,want)
  assert bytes(uc.mem_read(guest_base+device,0x10000))==expected
  cases+=1
  for changed in (not enabled,enabled):
   uc.mem_write(vsync,bytes([changed]));old=present_calls
   run('sub_8237BD60',device,0x1234567890)
   assert present_calls==old+1 and value()==(requested if changed else 0x80000000)
   struct.pack_into('>I',expected,13872,value())
   assert bytes(uc.mem_read(guest_base+device,0x10000))==expected
   cases+=1
# An unregistered device is passed unchanged to the original Present.
for enabled in (False,True):
 uc.mem_write(vsync,bytes([enabled]));before=bytes(uc.mem_read(guest_base+0x30000,0x10000))
 run('sub_8237BD60',0x30000,0)
 assert bytes(uc.mem_read(guest_base+0x30000,0x10000))==before;cases+=1
# Verify actual original encoder behavior, independently of the new policy.
mapping={0:1,1:1,2:2,4:3,0x80000000:0}
model_encoder=True
for requested,cycles in mapping.items():
 uc.mem_write(guest_base+device,b'\0'*0x10000)
 uc.mem_write(guest_base+device+48,struct.pack('>I',command))
 uc.mem_write(guest_base+device+56,struct.pack('>I',command+0x1000))
 uc.mem_write(guest_base+device+11028,struct.pack('>I',0x80000))
 uc.mem_write(guest_base+slot,struct.pack('>I',requested));encoded.clear()
 run('__imp__sub_8237B930',device,1)
 assert len(encoded)==1 and (encoded[0]>>8)&3==cycles,(requested,encoded,cycles)
 cases+=1
r=dict(result='PASS',version=version+'.0',cases=cases,actual_linked_aarch64_executed=True,
 original_encoder_interval_mapping={str(k):v for k,v in mapping.items()},zero_is_not_immediate=True,
 original_setter_executed=True,menu_change_applied_before_original_present=True,
 original_present_boundary_called=True,ppc_context_and_native_stack_preserved=True,
 only_interval_word_changed=True,unregistered_device_unchanged=True,
 gpu_fence_bypass_implemented=False,logging_service_disabled=True,hardware_fps_verified=False,
 elf_sha256=hashlib.sha256(data).hexdigest(),
 source_sha256=hashlib.sha256((root/'game/ports/switch/graphics/guest_present_interval.inc').read_bytes()).hexdigest())
(root/f'reports/guest-present-interval-native-{version}.json').write_text(json.dumps(r,indent=2));print(json.dumps(r,indent=2))
