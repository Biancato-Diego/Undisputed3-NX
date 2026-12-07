"""Compare final native wait wrapper to the untouched monitor, including wraparound."""
from pathlib import Path
loader=Path(__file__).with_name('check_portuguese_language.py').read_text(encoding='utf-8')
exec(compile(loader[:loader.index('\ngate=')],str(Path(__file__).with_name('check_portuguese_language.py')),'exec'),globals())
uc.mem_map(guest_base+0x10000,0x90000)
monitor,device,done_ptr,thread_data,tls=0x20000,0x30000,0x40000,0x50000,0x60000
rng=random.Random(111);cases=0;pauses=[0]
sleep_ns=200000 if tuple(map(int,version.split('.')))>=(0,114) else 50000
def store(address,value):uc.mem_write(guest_base+address,struct.pack('>I',value&0xffffffff))
def sleep_boundary(uc,address,size,user):
 if address!=symbols['svcSleepThread'][0]:return
 assert uc.reg_read(UC_ARM64_REG_X0)==sleep_ns
 pauses[0]+=1;uc.reg_write(UC_ARM64_REG_PC,uc.reg_read(UC_ARM64_REG_X30))
hook=uc.hook_add(UC_HOOK_CODE,sleep_boundary)
def run(name,caller,target,next_value,completed,cancelled,changed,same_state):
 uc.mem_write(guest_base+0x10000,b'\xA5'*0x90000);uc.mem_write(guest_base+guest_sp-512,b'\xA5'*512)
 uc.mem_write(context,b'\0'*0x4000)
 for i in range(32):put(i,0x1234567800000000+i)
 put(1,guest_sp);put(3,monitor);put(13,tls);put(30,0x1234567800000000|target)
 uc.mem_write(context+256,struct.pack('<Q',caller))
 store(monitor,device);store(monitor+8,completed^1 if changed else completed);store(monitor+12,2000)
 store(device+11024,done_ptr);store(device+11036,next_value);store(done_ptr,completed)
 uc.mem_write(guest_base+device+11069,bytes([2 if cancelled else 0]))
 store(tls+256,thread_data);store(thread_data+88,2000);store(thread_data+332,7)
 store(device+11016,7 if same_state else 8);store(device+11136,1 if same_state else 0)
 uc.reg_write(UC_ARM64_REG_X0,context);uc.reg_write(UC_ARM64_REG_X1,guest_base)
 uc.reg_write(UC_ARM64_REG_SP,native_stack-16);uc.reg_write(UC_ARM64_REG_X30,halt)
 pauses[0]=0;uc.emu_start(symbols[name][0],halt,count=20000)
 assert uc.reg_read(UC_ARM64_REG_PC)==halt and uc.reg_read(UC_ARM64_REG_SP)==native_stack-16
 return bytes(uc.mem_read(context,0x4000))+bytes(uc.mem_read(guest_base+0x10000,0x90000))+bytes(uc.mem_read(guest_base+guest_sp-512,512)),pauses[0]
for i in range(1600):
 next_value=rng.getrandbits(32);distance=rng.choice([0,1,2,7,32,0x7fffffff,0xfffffffe,0xffffffff])
 completed=(next_value-distance)&0xffffffff
 target=rng.choice([completed,next_value,(completed+1)&0xffffffff,(next_value+1)&0xffffffff,rng.getrandbits(32),0,0xffffffff])
 caller=rng.choice([0x8236F3C0,0x8236F3C0,0x8236F3C0,0x82123450,0xFFFFFFFF8236F3C0])
 cancelled=i%7==0;changed=i%2;same_state=i%3==0
 params=caller,target,next_value,completed,cancelled,changed,same_state
 expected,old_pauses=run('__imp__sub_82374768',*params)
 actual,new_pauses=run('sub_82374768',*params)
 pending=((next_value-target)&0xffffffff)<((next_value-completed)&0xffffffff)
 assert actual==expected,(i,params)
 assert old_pauses==0 and new_pauses==int(caller==0x8236F3C0 and not cancelled and pending),(i,params,new_pauses)
 cases+=1
uc.hook_del(hook)
# The new SDL reserve is the actual linked CVAR initial value, not a UI label.
queue=[a for n,(a,s) in symbols.items() if n.startswith('_ZZ') and 'FLAGS_audio_maxqframes_storage_v' in n and n.endswith('storage')]
assert len(queue)==1,queue
assert struct.unpack('<I',uc.mem_read(queue[0],4))[0]==12
report=dict(result='PASS',version=version+'.0',cases=cases,actual_linked_aarch64_executed=True,
 original_monitor_context_and_guest_memory_exact=True,all_nonvolatile_registers_stack_lr_preserved=True,
 only_pending_known_caller_sleeps=True,completed_cancelled_and_other_callers_not_delayed=True,
 real_sleep_argument_ns=sleep_ns,unsigned_fence_wraparound_checked=True,audio_maxqframes_linked_default=12,
 source_sha256=hashlib.sha256((root/'game/ports/switch/guest_fence_wait.inc').read_bytes()).hexdigest(),elf_sha256=hashlib.sha256(data).hexdigest(),hardware_fps_measured=False,audio_stutter_hardware_verified=False)
(root/('reports/guest-fence-native-'+version+'.json')).write_text(json.dumps(report,indent=2));print(json.dumps(report,indent=2))
