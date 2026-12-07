"""Execute linked ARM64 timing helper and unchanged original title rate setters."""
from pathlib import Path
loader=Path(__file__).with_name('check_portuguese_language.py').read_text(encoding='utf-8')
exec(compile(loader[:loader.index('\ngate=')],str(Path(__file__).with_name('check_portuguese_language.py')),'exec'),globals())
image=(root/'game/local-image/ufc3-image.bin').read_bytes()
uc.mem_map(guest_base+0x82000000,(len(image)+4095)&~4095);uc.mem_write(guest_base+0x82000000,image)
matches=[(n,a) for n,(a,z) in symbols.items() if 'adaptive' in n and 'State5FrameE' in n]
assert len(matches)==1,matches
frame=matches[0][1];state=context+0x8000;block=guest_base+0x833C80B8;cases=0
assert symbols['sub_8273BBE0'][0]!=symbols['__imp__sub_8273BBE0'][0]
def call(addr,*args):
 uc.reg_write(UC_ARM64_REG_SP,native_stack-16);uc.reg_write(UC_ARM64_REG_X30,halt)
 for i,arg in enumerate(args):uc.reg_write(UC_ARM64_REG_X0+i,arg)
 uc.emu_start(addr,halt,count=30000)
 assert uc.reg_read(UC_ARM64_REG_PC)==halt and uc.reg_read(UC_ARM64_REG_SP)==native_stack-16
 return uc.reg_read(UC_ARM64_REG_X0)
def original(hz):
 uc.mem_write(context,b'\0'*0x4000);put(1,guest_sp);put(3,hz)
 uc.mem_write(block,b'\xA5'*80);uc.mem_write(block+12,b'\0'*4)
 call(symbols['__imp__sub_82748C20'][0],context,guest_base)
 return bytes(uc.mem_read(block,80))
def reset():uc.mem_write(state-16,b'\xA5'*288);uc.mem_write(state,b'\0'*256)
def tick(now,on=True,paused=False,percent=100):
 global cases
 before=bytes(uc.mem_read(block,80))
 call(frame,state,block,now,on,paused,percent);after=bytes(uc.mem_read(block,80))
 assert uc.mem_read(state-16,16)==b'\xA5'*16 and uc.mem_read(state+256,16)==b'\xA5'*16
 allowed={b for o in (28,32,36,56,60) for b in range(o,o+4)}
 assert all(after[i]==before[i] for i in range(80) if i not in allowed)
 cases+=1;return after
def fields(blob):return [struct.unpack('>f',blob[o:o+4])[0] for o in (28,32,56,60)]
for hz in (25,30,50,60):
 baseline=original(hz);reset()
 assert struct.unpack('>I',baseline[8:12])[0]==hz
 f,ms,mult,inv=fields(baseline)
 assert abs(f-hz)<1e-5 and abs(ms-1000/hz)<1e-4 and abs(mult-60/hz)<1e-5
 for i in range(100):assert tick(1000000000+i*28000000,False)==baseline
 if hz!=60:
  reset()
  for i in range(100):assert tick(1000000000+i*28000000)==baseline
for fps in (30,35,36,40,50,60):
 baseline=original(60);reset();now=1000000000;period=1000000000//fps
 total=0
 for i in range(600):
  blob=tick(now);now+=period
  f,ms,mult,inv=fields(blob)
  assert 1<=mult<=2 and abs(mult*inv-1)<1e-5
  assert blob[8:16]==baseline[8:16]
  if i>=100:total+=ms
 assert abs(total/(500*period/1e6)-1)<.001,(fps,total)
 assert tick(now,False)==baseline
# The native helper must not rewrite game-set locked fields or half-rate scenes.
for lock in (1,2,0xffffffff):
 baseline=bytearray(original(60));baseline[12:16]=struct.pack('>I',lock);uc.mem_write(block,bytes(baseline));reset()
 for i in range(100):assert tick(1000000000+i*28000000)==baseline
baseline=original(60);reset();now=1000000000
for i in range(30):tick(now);now+=28000000
assert tick(now,True,True)==baseline
for i in range(30):tick(now);now+=28000000
assert tick(now+5000000000)==baseline
# Taking the lock after an adjustment restores only our five owned words.
original(60);reset();now=1
for i in range(30):tick(now);now+=28000000
uc.mem_write(block+12,struct.pack('>I',1));locked=tick(now)
assert abs(fields(locked)[0]-60)<1e-5 and struct.unpack('>I',locked[12:16])[0]==1
# Half-rate title values must not be replaced with a restore to60.
original(60);reset();now=1
for i in range(30):tick(now);now+=28000000
half=original(30);assert tick(now)==half
for percent in (0,25,50,75,100):
 baseline=original(60);reset();now=1
 for i in range(200):tick(now,percent=percent);now+=29000000
 expected=1000/60+(29-1000/60)*percent/100
 assert abs(fields(bytes(uc.mem_read(block,80)))[1]-expected)<0.0001
 assert tick(now,False,percent=percent)==baseline
# Runtime defaults in the actual ELF, independent of the helper test's100percent reference.
assert struct.unpack('<I',uc.mem_read(symbols['_ZN4ufc33gpu11performance12step_percentE'][0],4))[0]==75
assert struct.unpack('<I',uc.mem_read(symbols['_ZN4ufc33gpu11performance14rumble_percentE'][0],4))[0]==100
proof=dict(result='PASS',version=version+'.0',cases=cases,calibration_default_percent=75,calibration_percentages_executed=[0,25,50,75,100],actual_linked_aarch64_executed=True,original_rate_setters_executed=True,original_rates=[25,30,50,60],frame_hook_overrides_weak_alias=True,rate_field_preserved=True,non60_and_locked_blocks_untouched=True,only_five_timing_words_written=True,disabled_restores_original_block=True,pause_and_long_gap_restore=True,state_canaries_preserved=True,simulated_time_arithmetic_tested=True,title_physics_and_clock_hardware_verified=False,elf_sha256=hashlib.sha256(data).hexdigest(),source_sha256=hashlib.sha256((root/'game/ports/switch/graphics/adaptive_step.inc').read_bytes()).hexdigest())
(root/f'reports/adaptive-step-native-{version}.json').write_text(json.dumps(proof,indent=2));print(json.dumps(proof,indent=2))
