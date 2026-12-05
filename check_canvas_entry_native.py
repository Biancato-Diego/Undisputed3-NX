"""Execute both public game overrides, including their actual entry wrappers.
The old release must reproduce the accidental SDK-import gate stop. The fixed
release must reach the original game code and apply the selected canvas.
"""
from pathlib import Path
import os
loader=Path(__file__).with_name('check_portuguese_language.py').read_text(encoding='utf-8')
old=os.environ.get('UFC3_TEST_OLD_CANVAS_ENTRY')=='1'
if old:loader=loader.replace("elf=root/'build/kernel-core/kernel-probe.elf'","elf=root/'build/startup-symbols-0.101/kernel-probe.elf'")
exec(compile(loader[:loader.index('\ngate=')],str(Path(__file__).with_name('check_portuguese_language.py')),'exec'),globals())
image=(root/'game/local-image/ufc3-image.bin').read_bytes()
uc.mem_map(guest_base+0x82000000,(len(image)+4095)&~4095);uc.mem_write(guest_base+0x82000000,image)
value=symbols['_ZZN4ufc33gpu5video10Startup540EvE5value'][0]
guard=symbols['_ZGVZN4ufc33gpu5video10Startup540EvE5value'][0]
gates={a for n,(a,s) in symbols.items() if 'RequireSupportedGuestImport' in n}
mode_low=False;seen=[]
class ImportGateStop(Exception):pass
def ret(v=0):
 uc.reg_write(UC_ARM64_REG_X0,v);uc.reg_write(UC_ARM64_REG_PC,uc.reg_read(UC_ARM64_REG_X30))
def boundary(uc,address,size,user_data):
 if address in gates:
  p=uc.reg_read(UC_ARM64_REG_X0);name=bytes(uc.mem_read(p,80)).split(b'\0')[0].decode()
  seen.append(name);raise ImportGateStop(name)
 if address==symbols['__imp__XGetVideoMode'][0]:
  w,h=(960,540) if mode_low else (1280,720)
  uc.mem_write(guest_base+get(3),struct.pack('>12I',w,h,0,1,1,0x42700000,1,0x4a,1,0,0,0));ret();return
 if address==symbols['sub_827A4850'][0]:
  uc.mem_write(guest_base+get(3),b'\0'*get(4));ret();return
 if address==symbols['__cxa_guard_acquire'][0]:
  ret(0 if uc.mem_read(uc.reg_read(UC_ARM64_REG_X0),1)[0] else 1);return
 if address==symbols['__cxa_guard_release'][0]:
  uc.mem_write(uc.reg_read(UC_ARM64_REG_X0),b'\1');ret();return
 if address in log_services:ret();return
log_services={a for n,(a,s) in symbols.items() if 'GetLoggerRaw' in n or 'RegisterLogCategory' in n}
uc.hook_add(UC_HOOK_CODE,boundary)
def run(name,arg):
 uc.mem_write(context,b'\0'*0x4000);put(1,guest_sp);put(3,arg)
 for i in range(14,32):put(i,0x1234567800000000+i)
 uc.mem_write(context+256,struct.pack('<Q',0x82123450))
 uc.mem_write(value,bytes([int(mode_low)]));uc.mem_write(guard,b'\1'+b'\0'*7)
 uc.reg_write(UC_ARM64_REG_SP,native_stack-16);uc.reg_write(UC_ARM64_REG_X30,halt)
 uc.reg_write(UC_ARM64_REG_X0,context);uc.reg_write(UC_ARM64_REG_X1,guest_base)
 uc.emu_start(symbols[name][0],halt,count=100000)
 assert uc.reg_read(UC_ARM64_REG_PC)==halt and get(1)==guest_sp
 assert uc.reg_read(UC_ARM64_REG_SP)==native_stack-16
 assert all(get(i)==0x1234567800000000+i for i in range(14,32))
cases=0;viewport=((-31939<<16)-32584)&0xffffffff
if old:
 for name,arg in [('sub_82748AE8',2),('sub_8273AAA8',outputs)]:
  try:run(name,arg)
  except ImportGateStop as e:assert str(e)==name;cases+=1
  else:raise AssertionError('0.101 wrapper unexpectedly bypassed its real import gate')
 r=dict(result='REPRODUCED',version='0.101.0',cases=cases,actual_linked_entry_wrappers_executed=True,exact_hardware_stop_reproduced=True,blocked_function=seen,elf_sha256=hashlib.sha256(data).hexdigest())
 report='canvas-entry-old-stop-0.101'
else:
 for mode_low in (False,True):
  for i in range(32):
   uc.mem_write(guest_base+outputs-16,b'\xA5'*64)
   run('sub_8273AAA8',outputs)
   w,h=(960,540) if mode_low else (1280,720)
   assert struct.unpack('>4I',uc.mem_read(guest_base+outputs,16))==(w,h,w,h)
   assert uc.mem_read(guest_base+outputs-16,16)==b'\xA5'*16 and uc.mem_read(guest_base+outputs+20,16)==b'\xA5'*16
   cases+=1
  for mode in (0,1,2,4,8,16,32,64,65,128,256):
   uc.mem_write(guest_base+viewport,b'\xA5'*80)
   run('__imp__sub_82748AE8',mode);expected=bytearray(uc.mem_read(guest_base+viewport,80))
   if mode_low and mode==64:expected[44:56]=struct.pack('>3I',270,960,540)
   uc.mem_write(guest_base+viewport,b'\xA5'*80)
   run('sub_82748AE8',mode)
   assert uc.mem_read(guest_base+viewport,80)==bytes(expected);cases+=1
 assert not seen
 r=dict(result='PASS',version=version+'.0',cases=cases,actual_linked_entry_wrappers_executed=True,mode2_hardware_startup_path_executed=True,no_game_function_sent_to_import_gate=True,backbuffer_540_and_720_checked=True,all_other_viewport_modes_preserved=True,abi_and_canaries_preserved=True,video_memzero_logging_and_configuration_boundaries_modeled=True,elf_sha256=hashlib.sha256(data).hexdigest(),switch_startup_verified=False)
 report='canvas-entry-native-'+version
(root/('reports/'+report+'.json')).write_text(json.dumps(r,indent=2));print(json.dumps(r,indent=2))
