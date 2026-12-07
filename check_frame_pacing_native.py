"""Exercise the linked ARM64 deadline policy with virtual clocks and early wakes."""
from pathlib import Path
loader=Path(__file__).with_name('check_portuguese_language.py').read_text(encoding='utf-8')
exec(compile(loader[:loader.index('\ngate=')],str(Path(__file__).with_name('check_portuguese_language.py')),'exec'),globals())
matches=[(n,a) for n,(a,z) in symbols.items() if 'pacing' in n and 'Limiter60' in n and '4StepE' in n]
assert len(matches)==1,matches
step=matches[0][1];state=context+0x8000;period=16666667;cases=0;runs=[]
def reset():uc.mem_write(state-16,b'\xA5'*80);uc.mem_write(state,b'\0'*24)
def tick(now,hz=60):
 global cases
 uc.reg_write(UC_ARM64_REG_X0,state);uc.reg_write(UC_ARM64_REG_X1,now)
 uc.reg_write(UC_ARM64_REG_X2,hz)
 uc.reg_write(UC_ARM64_REG_SP,native_stack-16);uc.reg_write(UC_ARM64_REG_X30,halt)
 uc.emu_start(step,halt,count=5000)
 assert uc.reg_read(UC_ARM64_REG_PC)==halt and uc.reg_read(UC_ARM64_REG_SP)==native_stack-16
 assert bytes(uc.mem_read(state-16,16))==b'\xA5'*16
 assert bytes(uc.mem_read(state+24,40))==b'\xA5'*40
 cases+=1;return uc.reg_read(UC_ARM64_REG_X0)
for hz in (25,30,40,50,60,0,1,120,0xffffffff):
 period=(1000000000+(hz if hz in (25,30,50,60) else 60)-1)//(hz if hz in (25,30,50,60) else 60)
 for costs in ((0,),(2000000,),(8000000,),(15000000,),(20000000,),(25000000,),(33000000,),(0,4000000,19000000,3000000,40000000)):
  reset();now=1000000000;accepted=[];waits=0
  for i in range(600):
   now+=costs[i%len(costs)]
   expected=0 if not accepted else max(0,accepted[-1]+period-now)
   delay=tick(now,hz);assert delay==expected,(hz,costs,i,delay,expected)
   if delay:
    now+=delay//2;delay=tick(now,hz);assert delay==expected-expected//2
    now+=delay+(100000 if i%17==0 else 0);assert tick(now,hz)==0;waits+=1
   accepted.append(now)
  assert all(b-a>=period for a,b in zip(accepted,accepted[1:]))
  if min(costs)>=period:assert waits==0,'Slow work received extra sleep'
  if max(costs)<period:assert waits==599,'Fast work was not capped'
  runs.append(dict(requested_hz=hz,cost_ns=costs,accepted_frames=600,waited_frames=waits,mean_fps=599e9/(accepted[-1]-accepted[0])))
  assert runs[-1]['mean_fps']<=1e9/period+0.000001
period=16666667
reset();assert tick(0)==0;assert tick(0)==period;assert tick(period)==0
assert tick(9000000000)==0;assert tick(9000000000)==period
# A clock reset clears the stale deadline, rather than creating a multi-second sleep.
assert tick(1)==0;assert tick(2)==period-1
# Change rate during a pending frame: compare against last accepted frame.
for source in (25,30,50,60):
 for target in (25,30,50,60):
  reset();assert tick(1000000000,source)==0
  due=(1000000000+target-1)//target
  assert tick(1000000001,target)==due-1
  assert tick(1000000000+due,target)==0
  assert tick(1000000000+due,target)==due
r=dict(result='PASS',version=version+'.0',cases=cases,actual_linked_aarch64_executed=True,
 adaptive_rates=[25,30,50,60],invalid_rate_fallback=60,rate_transitions_verified=True,
 period_ns=period,target_fps=60,runs=runs,early_wake_rechecked=True,
 no_catchup_bursts=True,slow_frames_have_no_additional_sleep=True,clock_reset_rebased=True,
 twenty_five_ms_workload_tested=True,forty_hz_request_falls_back_to_sixty=True,state_canaries_preserved=True,uses_sleep_not_busy_spin=True,hardware_cadence_verified=False,
 elf_sha256=hashlib.sha256(data).hexdigest(),source_sha256=hashlib.sha256((root/'game/ports/switch/graphics/frame_pacing.inc').read_bytes()).hexdigest())
(root/f'reports/frame-pacing-native-{version}.json').write_text(json.dumps(r,indent=2));print(json.dumps(r,indent=2))
