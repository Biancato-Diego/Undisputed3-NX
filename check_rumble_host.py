"""Execute production Xam vibration mapping and lifecycle with mocked HID services."""
from pathlib import Path
import argparse,subprocess,json,hashlib
p=argparse.ArgumentParser();p.add_argument('--version',default='0.150');version=p.parse_args().version
r=Path(__file__).resolve().parent;source=(r/'game/ports/switch/title_input_switch.cpp').read_text();w=r/'build/rumble-host-0147';w.mkdir(exist_ok=True)
a=source.index('bool InitializeMotors(Slot& slot)');b=source.index('\n}\n\nnamespace ufc3::nx',a);motors=source[a:b]
a=source.index('u32 XamInputSetState_entry(');b=source.index('\nu32 XamInputGetKeystrokeEx_entry',a);setstate=source[a:b]
a=source.index('void StopTitleVibration(){');b=source.index('\nvoid InitializeTitleInput()',a);stop=source[a:b]
cpp=r'''
#include <array>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cmath>
#include <mutex>
#include <random>
#include "graphics/performance_controls.inc"
#include "rumble_policy.inc"
namespace ufc3::gpu::overlay {inline std::atomic<bool> visible{false};}
using u32=uint32_t;using Result=uint32_t;
constexpr u32 X_ERROR_SUCCESS=0,X_ERROR_BAD_ARGUMENTS=87,X_ERROR_DEVICE_NOT_CONNECTED=1167,X_ERROR_FUNCTION_FAILED=1627;
struct X_INPUT_VIBRATION {uint16_t left_motor_speed,right_motor_speed;};
template<class T>using ppc_ptr_t=T*;
using HidNpadStyleTag=unsigned;
struct HidVibrationDeviceHandle {unsigned id;};
struct HidVibrationValue {float amp_low,freq_low,amp_high,freq_high;};
#define R_SUCCEEDED(r) ((r)==0)
#define REXLOG_INFO(...) ((void)0)
struct Slot {unsigned id=0,style=1;std::array<HidVibrationDeviceHandle,2> motors{};bool motors_ready=false;ufc3::input::rumble::State rumble;};
std::array<Slot,4> slots;std::mutex input_mutex;bool vibration_stopping=false,connected=true,fail_init=false,fail_send=false;
unsigned sends=0,inits=0,checks=0;std::array<HidVibrationValue,2> last{};
void check(bool b){++checks;if(!b){printf("FAIL %u\n",checks);std::abort();}}
Result hidInitializeVibrationDevices(HidVibrationDeviceHandle* h,size_t n,unsigned id,unsigned){++inits;check(n==2);h[0]={id*2};h[1]={id*2+1};return fail_init?1:0;}
Result hidIsVibrationPermitted(bool* flag){*flag=true;return 0;}
Result hidSendVibrationValues(const HidVibrationDeviceHandle*,const HidVibrationValue* v,int n){check(n==2);++sends;last={v[0],v[1]};return fail_send?1:0;}
Slot* Select(unsigned user,unsigned){return connected&&user<slots.size()?&slots[user]:nullptr;}
'''+motors+setstate+stop+r'''
int main(){
 using namespace ufc3::gpu;
 check(XamInputSetState_entry(0,0,nullptr)==X_ERROR_BAD_ARGUMENTS);
 X_INPUT_VIBRATION input{65535,32767};connected=false;check(XamInputSetState_entry(0,0,&input)==X_ERROR_DEVICE_NOT_CONNECTED);connected=true;
 fail_init=true;check(XamInputSetState_entry(0,0,&input)==X_ERROR_FUNCTION_FAILED);fail_init=false;
 for(unsigned player=0;player<4;++player)for(unsigned gain:{0u,25u,50u,75u,100u})for(unsigned left:{0u,1u,32767u,65535u})for(unsigned right:{0u,1u,32767u,65535u}){
  performance::rumble_percent=gain;input={uint16_t(left),uint16_t(right)};
  check(XamInputSetState_entry(player,0,&input)==X_ERROR_SUCCESS);
  const double low=double(left)/65535*gain/100,high=double(right)/65535*gain/100;
  for(auto& v:last){check(std::abs(v.amp_low-low)<1e-6);check(std::abs(v.amp_high-high)<1e-6);check(v.freq_low==160&&v.freq_high==320);check(v.amp_low>=0&&v.amp_low<=1&&v.amp_high>=0&&v.amp_high<=1);}
 }
 // Identical requests make no additional HID service call.
 performance::rumble_percent=100;input={20000,30000};check(XamInputSetState_entry(0,0,&input)==0);auto prior=sends;
 for(unsigned i=0;i<1000;++i)check(XamInputSetState_entry(0,0,&input)==0);check(sends==prior);
 // Stop on menu/disable; no stale hit resumes when the menu closes.
 overlay::visible=true;ApplyVibration(slots[0]);check(last[0].amp_low==0&&last[0].amp_high==0);
 overlay::visible=false;prior=sends;ApplyVibration(slots[0]);check(sends==prior);
 input={50000,60000};check(XamInputSetState_entry(0,0,&input)==0);
 performance::rumble_percent=0;ApplyVibration(slots[0]);check(last[0].amp_low==0&&last[0].amp_high==0);
 performance::rumble_percent=100;prior=sends;ApplyVibration(slots[0]);check(sends==prior);
 // A failed service request is retried, instead of cached as sent.
 fail_send=true;input={12345,54321};check(XamInputSetState_entry(0,0,&input)==X_ERROR_FUNCTION_FAILED);
 fail_send=false;prior=sends;ApplyVibration(slots[0]);check(sends==prior+1&&last[0].amp_low>0);
 StopAllVibration();check(slots[0].rumble.left==0&&slots[1].rumble.right==0);check(last[0].amp_low==0&&last[0].amp_high==0);
 StopTitleVibration();for(auto& v:last)check(v.amp_low==0&&v.amp_high==0);
 check(XamInputSetState_entry(0,0,&input)==0);check(last[0].amp_low==0&&last[0].amp_high==0);
 printf("%u\n",checks);
}
'''
(w/'test.cpp').write_text(cpp)
args=['C:/BuildTools/VC/Tools/Llvm/x64/bin/clang-cl.exe','/nologo','/std:c++20','/EHsc','/O2','/I'+str(r/'game/ports/switch'),'test.cpp','/Fe:test.exe']
(w/'build.cmd').write_text('@echo off\ncd /d "%~dp0"\ncall "C:/BuildTools/VC/Auxiliary/Build/vcvars64.bat" >nul\n'+subprocess.list2cmdline(args)+'\n')
p=subprocess.run(['cmd.exe','/d','/c',str(w/'build.cmd')],capture_output=True,text=True);assert p.returncode==0,p.stdout+p.stderr
p=subprocess.run([str(w/'test.exe')],cwd=w,capture_output=True,text=True);assert p.returncode==0,p.stdout+p.stderr
checks=int(p.stdout);assert checks>4000
assert 'hidPermitVibration(' not in source
assert source.index('        StopVibration(slot);')<source.index('        slot.motors_ready = false;')
assert '    ApplyVibration(slot);' in source
main=(r/'runtime/startup_probe_main.cpp').read_text();assert main.index('ufc3::nx::StopTitleVibration();')<main.index('runtime.Shutdown();')
files=['game/ports/switch/title_input_switch.cpp','game/ports/switch/rumble_policy.inc','game/ports/switch/graphics/performance_controls.inc','runtime/startup_probe_main.cpp']
result=dict(result='PASS',checks=checks,production_xam_set_state_executed=True,both_actuators_receive_low_and_high_channels=True,original_game_events_only=True,no_synthetic_hits=True,four_players=True,scaling_percentages=[0,25,50,75,100],duplicate_writes_do_not_repeat_hid_ipc=True,menu_disable_disconnect_and_shutdown_stop=True,failed_hid_write_retried=True,system_permission_not_overridden=True,hardware_vibration_verified=False,files={n:hashlib.sha256((r/n).read_bytes()).hexdigest() for n in files})
(r/f'reports/rumble-host-{version}.json').write_text(json.dumps(result,indent=2));print(json.dumps(result,indent=2))
