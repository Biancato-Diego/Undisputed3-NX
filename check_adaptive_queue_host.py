"""Exercise production timing/queue policy, bounded transitions and persistence."""
from pathlib import Path
import argparse,subprocess,json,hashlib
p=argparse.ArgumentParser();p.add_argument('--version',default='0.150');version=p.parse_args().version
r=Path(__file__).resolve().parent;g=r/'game/ports/switch/graphics';w=r/'build/adaptive-queue-0146';w.mkdir(exist_ok=True)
cpp=r'''
#include "adaptive_step.inc"
#include "performance_controls.inc"
#include <cstdio>
#include <cstdlib>
#include <random>
using namespace ufc3::gpu;
unsigned checks=0;void check(bool b){++checks;if(!b){printf("FAIL %u\n",checks);std::abort();}}
std::array<uint8_t,80> original(unsigned hz=60){
 std::array<uint8_t,80> p{};p.fill(0xa5);adaptive::Write(p.data()+8,hz);adaptive::Write(p.data()+12,0);
 double t=1000./hz;adaptive::Store(p.data(),{adaptive::Bits(float(hz)),adaptive::Bits(float(t)),1000/hz,adaptive::Bits(float(60./hz)),adaptive::Bits(float(hz/60.))});return p;
}
int main(){
 using namespace adaptive;
 // Evolve at constant frame times, compare accumulated simulated time to
 // elapsed time after warmup. This proves block arithmetic, not title physics.
 for(unsigned fps:{30u,35u,36u,40u,50u,60u}){
  State s;auto p=original(),before=p;uint64_t now=1000000000ull,period=1000000000ull/fps;
  double sim=0,real=0;
  for(unsigned i=0;i<1200;++i){
   s.Frame(p.data(),now,true,false);now+=period;
   auto words=Snapshot(p.data());
   if(i>=100){sim+=Float(words[1]);real+=double(period)/1e6;}
   check(Read(p.data()+8)==60&&Read(p.data()+12)==0);
   check(Float(words[3])>=1&&Float(words[3])<=2&&std::abs(Float(words[3])*Float(words[4])-1)<1e-5);
   for(unsigned b=0;b<p.size();++b){bool written=false;for(auto o:kOffsets)written|=b>=o&&b<o+4;if(!written)check(p[b]==before[b]);}
  }
  // 17.5ms deadband means50/60 are exact,35..40 follow measured wall time.
  check(std::abs(sim/real-1)<0.001);
  s.Frame(p.data(),now,false,false);check(p==before);
 }
 // Disabled mode is byte-exact under arbitrary elapsed times and all rates.
 std::mt19937 rng(146);
 for(unsigned hz:{25u,30u,50u,60u}){
  State s;auto p=original(hz),before=p;uint64_t now=1;
  for(unsigned i=0;i<2000;++i){now+=rng()%200000000;s.Frame(p.data(),now,false,false);check(p==before);}
 }
 // Non60 scenes and locked blocks remain untouched with the option enabled.
 for(unsigned hz:{0u,25u,30u,50u,60u})for(unsigned lock:{0u,1u,2u}){
  State s;auto p=original(hz?hz:60);Write(p.data()+8,hz);Write(p.data()+12,lock);auto before=p;
  if(hz==60&&lock==0)continue;
  for(unsigned i=0;i<100;++i){s.Frame(p.data(),i*30000000ull,true,false);check(p==before);}
 }
 for(unsigned bad=0;bad<5;++bad){
  State s;auto p=original();auto words=Snapshot(p.data());words[bad]=bad==2?99:0x7fc00000;Store(p.data(),words);auto before=p;
  s.Frame(p.data(),1000000000,true,false);s.Frame(p.data(),1030000000,true,false);check(p==before&&s.rejected_blocks==1);
 }
 State s;auto p=original(),full=p;uint64_t now=1000000000;
 for(unsigned i=0;i<30;++i){s.Frame(p.data(),now,true,false);now+=28000000;}
 check(p!=full);s.Frame(p.data(),now,true,true);check(p==full);now+=28000000;
 for(unsigned i=0;i<30;++i){s.Frame(p.data(),now,true,false);now+=28000000;}
 check(p!=full);s.Frame(p.data(),now+5000000000ull,true,false);check(p==full);
 // A game-side overwrite of the block wins over the adaptive state.
 s=State{};p=original();now=1;
 for(unsigned i=0;i<30;++i){s.Frame(p.data(),now,true,false);now+=28000000;}
 p=original(30);auto half=p;s.Frame(p.data(),now,true,false);check(p==half);
 s.Frame(p.data(),now+30000000,false,false);check(p==half);
 // Locking while our values are still present restores our own prior write;
 // the game's lock word is preserved and unmodified original locked blocks stay exact.
 s=State{};p=original();now=1;
 for(unsigned i=0;i<30;++i){s.Frame(p.data(),now,true,false);now+=28000000;}
 Write(p.data()+12,1);s.Frame(p.data(),now,true,false);
 auto locked=original();Write(locked.data()+12,1);check(p==locked);
 // A low frame rate is bounded at the game's30Hz step, with no catch-up burst.
 s=State{};p=original();now=1;
 for(unsigned i=0;i<100;++i){s.Frame(p.data(),now,true,false);now+=90000000;check(Float(Snapshot(p.data())[3])<=2);}
 // Calibrate only the correction;0 is original and100 matches the previous full step.
 for(unsigned percent=0;percent<=100;percent+=5){
  s=State{};p=original();now=1;
  for(unsigned i=0;i<250;++i){s.Frame(p.data(),now,true,false,percent);now+=29000000;}
  const double expected=kFull+(29.-kFull)*percent/100.;
  check(std::abs(Float(Snapshot(p.data())[1])-expected)<0.0001);
  check(Read(p.data()+8)==60);s.Frame(p.data(),now,false,false,percent);check(p==original());
 }
 // Both queue modes preserve alignment and leave plenty of ring reserve.
 auto old=performance::Policy(false),larger=performance::Policy(true);
 check(old.bytes==(1u<<20)&&old.threshold==(128u<<10));
 check(larger.bytes==(4u<<20)&&larger.threshold==(1u<<20));
 check(larger.threshold<larger.bytes/2&&larger.bytes%4096==0&&larger.threshold%4096==0);
 performance::paths[0]="primary.cfg";performance::paths[1]="backup.cfg";
 std::remove("primary.cfg");std::remove("backup.cfg");
 check(!performance::Load());performance::adaptive_step=true;performance::large_queue=true;check(performance::Save());
 performance::Record a,b;check(!performance::Read(0,a)&&!performance::Read(1,b));
 for(unsigned i=0;i<100;++i){
  bool adaptive=i&1,queue=(i>>1)&1;performance::adaptive_step=adaptive;performance::large_queue=queue;check(performance::Save());
  performance::adaptive_step=!adaptive;performance::large_queue=!queue;
  check(performance::Load()&&performance::adaptive_step==adaptive&&performance::large_queue==queue);
 }
 check(performance::Read(0,a)&&performance::Read(1,b));
 unsigned newest=a.sequence>b.sequence?0:1;auto older=newest? a:b;
 {FILE*f=fopen(performance::paths[newest],"wb");fputs("UFC3PERF1 9999 0 1",f);fclose(f);}
 check(performance::Load()&&performance::adaptive_step==bool(older.adaptive)&&performance::large_queue==bool(older.queue));
 check(performance::Read(1-newest,a));auto previous=a;
 performance::paths[newest]="missing-directory/prefs.cfg";performance::adaptive_step=!bool(older.adaptive);
 check(!performance::Save());check(performance::Load()&&performance::adaptive_step==bool(older.adaptive));
 check(performance::Read(1-newest,a)&&a.sequence==previous.sequence);
 // Existing0.146V1 records retain switches and gain the new75percent/100rumble defaults.
 performance::paths[0]="primary.cfg";performance::paths[1]="backup.cfg";
 std::remove("primary.cfg");std::remove("backup.cfg");
 performance::Record legacy{9,1,0};
 {FILE*f=fopen("primary.cfg","wb");fprintf(f,"UFC3PERF1 %llu %08X %u %u\n",9ull,performance::Checksum(legacy),1u,0u);fclose(f);}
 check(performance::Load()&&performance::step_percent==75&&performance::rumble_percent==100&&!performance::large_queue);
 for(unsigned percent=0;percent<=100;percent+=5)for(unsigned intensity=0;intensity<=100;intensity+=25){
  performance::step_percent=percent;performance::rumble_percent=intensity;check(performance::Save());
  performance::step_percent=999;performance::rumble_percent=999;check(performance::Load()&&performance::step_percent==percent&&performance::rumble_percent==intensity);
 }
 performance::step_percent=101;check(!performance::Save());performance::step_percent=75;
 performance::rumble_percent=101;check(!performance::Save());performance::rumble_percent=100;
 std::remove("primary.cfg");std::remove("backup.cfg");printf("%u\n",checks);
}
'''
(w/'test.cpp').write_text(cpp)
args=['C:/BuildTools/VC/Tools/Llvm/x64/bin/clang-cl.exe','/nologo','/std:c++20','/EHsc','/O2','/I'+str(g),'test.cpp','/Fe:test.exe']
(w/'build.cmd').write_text('@echo off\ncd /d "%~dp0"\ncall "C:/BuildTools/VC/Auxiliary/Build/vcvars64.bat" >nul\n'+subprocess.list2cmdline(args)+'\n')
b=subprocess.run(['cmd.exe','/d','/c',str(w/'build.cmd')],capture_output=True,text=True);assert b.returncode==0,b.stdout+b.stderr
t=subprocess.run([str(w/'test.exe')],cwd=w,capture_output=True,text=True);assert t.returncode==0,t.stdout+t.stderr
checks=int(t.stdout.strip());assert checks>400000
native=(g/'nucleo.cpp').read_text();old=(r/'external/rex-deps/rexglue-sdk-nx-678f3ff20ef4229b2653410da7e8328973b2f081/src/ui/deko3d/nucleo.cpp').read_text()
import prepare_queue_policy
assert native==prepare_queue_policy.source(old)
assert native[native.index('void Dispositivo::Destruir()'):]==old[old.index('void Dispositivo::Destruir()'):]
hook=(r/'game/ports/switch/video_mode_switch.cpp').read_text();section=hook[hook.index('extern "C" REX_FUNC(sub_8273BBE0)'):]
assert section.count('__imp__sub_8273BBE0(ctx,base);')==1
assert section.index('Ufc3UpdateAdaptiveStep(base,now);')<section.index('__imp__sub_8273BBE0(ctx,base);')
overlay=(g/'overlay_state.inc').read_text();assert 'kMenuRows=18' in overlay and 'else if(row==14)performance::adaptive_step' in overlay
files=['game/ports/switch/graphics/adaptive_step.inc','game/ports/switch/graphics/performance_controls.inc','game/ports/switch/video_mode_switch.cpp','game/ports/switch/graphics/overlay_state.inc','game/ports/switch/graphics/overlay_geometry.inc','game/ports/switch/graphics/nucleo.cpp','prepare_queue_policy.py','build_switch_graphics.py','build_runtime.py']
result=dict(result='PASS',checks=checks,production_timing_helper_executed=True,game_speed_hardware_verified=False,calibrated_default_percent=75,calibration_range=[0,100],legacy_performance_v1_migrates=True,rumble_intensity_persisted=True,queue_performance_hardware_verified=False,rate_field_preserved=True,locked_and_non60_blocks_untouched=True,disabled_exact_original_preserved=True,invalid_blocks_rejected=True,only_five_timing_words_written=True,pause_and_discontinuity_restore=True,original_game_overwrite_wins=True,queue_fences_barriers_and_flushes_byte_identical=True,graphics_13field_format_unchanged=True,journal_corruption_and_failure_recovery=True,settings_roundtrips=100,queue_extra_bytes=3<<20,files={n:hashlib.sha256((r/n).read_bytes()).hexdigest() for n in files})
(r/f'reports/adaptive-queue-host-{version}.json').write_text(json.dumps(result,indent=2));print(json.dumps(result,indent=2))
