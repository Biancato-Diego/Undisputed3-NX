"""Exercise menu routes, output skip cadence, interval failures and HUD visibility."""
from pathlib import Path
import subprocess,json,hashlib
root=Path(__file__).resolve().parent;w=root/'build/display-controls-0128';w.mkdir(exist_ok=True)
(w/'deko3d.h').write_text('''#pragma once
#include <cstdint>
using DkCmdBuf=int;struct DkShader{};
constexpr int DkStageFlag_GraphicsMask=3,DkStage_Vertex=0,DkPrimitive_Triangles=3,DK_UNIFORM_BUF_ALIGNMENT=256;
inline unsigned draw_calls=0;
template<class...A>void dkCmdBufBindShaders(A...){}
template<class...A>void dkCmdBufBindStorageBuffer(A...){}
template<class...A>void dkCmdBufDraw(A...){++draw_calls;}
''')
cpp=r'''
#include "overlay_draw.inc"
#include "display_interval.inc"
#include <cstdlib>
#include <cmath>
using namespace ufc3::gpu;
void check(bool x){if(!x)std::abort();}
struct Upload{uint8_t*cpu;uint64_t gpu;explicit operator bool()const{return cpu;}};
struct Core{
 std::vector<uint8_t> buffer=std::vector<uint8_t>(4*1024*1024);unsigned uploads=0;
 template<class B>bool CargarShader(DkShader&,const B&,const char*){return true;}
 Upload Reservar(unsigned bytes,unsigned){check(bytes<=buffer.size());++uploads;return {buffer.data(),1};}
 void InvalidarCodigoSiHaceFalta(){}
};
int main(){
 unsigned cases=0;overlay::Input in;overlay::visible=true;
 auto press=[&](int row){overlay::selection=row;in.Poll(0,1);in.Poll(overlay::kA,2);};
 press(8);check(!overlay::show_fps);press(8);check(overlay::show_fps);cases+=2;
 press(9);check(overlay::vsync);press(9);check(!overlay::vsync);cases+=2;
 press(14);check(!performance::adaptive_step);press(14);check(performance::adaptive_step);cases+=2;
 press(15);check(!performance::large_queue);press(15);check(performance::large_queue);cases+=2;
 performance::step_percent=75;press(16);check(performance::step_percent==80);cases++;
 in.Poll(0,1);in.Poll(overlay::kLeft,2);check(performance::step_percent==75);cases++;
 performance::rumble_percent=0;press(17);check(performance::rumble_percent==25);cases++;
 in.Poll(0,1);in.Poll(overlay::kLeft,2);check(performance::rumble_percent==0);performance::rumble_percent=100;cases++;
 press(10);check(overlay::output_frameskip==1);++cases;
 for(bool menu:{false,true})for(int skip:{0,1}){
  overlay::visible=menu;overlay::output_frameskip=skip;unsigned omitted=0;
  for(unsigned frame=0;frame<600;++frame){const bool v=overlay::SkipOutput(frame);check(v==(skip&&!menu&&(frame%2)));omitted+=v;++cases;}
  check(omitted==(skip&&!menu?300u:0u));
 }
 overlay::visible=true;overlay::edge_aa=false;overlay::fxaa=true;overlay::fsr=true;
 // Right from FXAA -> game AA -> OFF. OFF preserves independent FSR selection.
 press(2);check(overlay::edge_aa&&!overlay::fxaa);press(2);
 check(!overlay::edge_aa&&!overlay::fxaa&&overlay::fsr&&overlay::bilinear);cases+=2;
 press(3);check(!overlay::fsr&&!overlay::fxaa);++cases;
 for(int stage=1;stage<=4;++stage){press(12);check(overlay::fsr_diagnostic==stage%4&&!overlay::fsr&&!overlay::fxaa);++cases;}
 for(unsigned locale:{9u,1u})for(int row=0;row<overlay::kMenuRows;++row){
  ufc3::language::active=locale;overlay::selection=row;
  const int first=overlay::FirstVisibleRow();check(first<=row&&row<first+overlay::kVisibleRows);
  auto g=overlay::Geometry();check(!g.empty());
  for(auto&p:g)check(std::isfinite(p.x)&&std::isfinite(p.y)&&p.x>=-1&&p.x<=1&&p.y>=-1&&p.y<=1);++cases;
 }
 overlay::visible=true;overlay::selection=0;in.Poll(0,3);in.Poll(overlay::kUp,4);check(overlay::selection==overlay::kMenuRows-1);++cases;
 in.Poll(0,5);in.Poll(overlay::kDown,6);check(overlay::selection==0);++cases;
 press(13);check(!overlay::auto_fps);press(13);check(overlay::auto_fps);cases+=2;
 overlay::auto_fps=false;
 press(11);check(overlay::auto_fps&&overlay::show_fps&&!overlay::vsync&&!overlay::output_frameskip&&!overlay::fsr_diagnostic);++cases;
 DisplayInterval interval;unsigned calls=0;
 auto yes=[&](int x){++calls;check(x==0||x==1);return true;};
 check(interval.Update(false,yes)&&interval.Applied()==0&&calls==1);++cases;
 check(interval.Update(false,yes)&&calls==1);++cases;
 check(!interval.Update(true,[&](int x){++calls;check(x==1);return false;})&&interval.Applied()==0);++cases;
 check(interval.Update(true,yes)&&calls==3&&interval.Applied()==1);++cases;
 interval.Reset();check(interval.Update(false,yes)&&calls==4&&interval.Applied()==0);++cases;
 Core core;
 for(bool menu:{false,true})for(bool fps:{false,true}){
  overlay::visible=menu;overlay::show_fps=fps;draw_calls=0;core.uploads=0;
  overlay::Draw(core,0);check(draw_calls==unsigned(menu||fps)&&core.uploads==unsigned(menu||fps));++cases;
 }
 printf("%u\n",cases);
}
'''
(w/'test.cpp').write_text(cpp)
args=['C:/BuildTools/VC/Tools/Llvm/x64/bin/clang-cl.exe','/nologo','/std:c++20','/EHsc','/O2','/I'+str(w),'/I'+str(root/'game/ports/switch/graphics'),str(w/'test.cpp'),'/Fe:'+str(w/'test.exe')]
(w/'build.cmd').write_text('@echo off\ncd /d "%~dp0"\ncall "C:/BuildTools/VC/Auxiliary/Build/vcvars64.bat" >nul\n'+subprocess.list2cmdline(args)+'\n')
p=subprocess.run(['cmd.exe','/d','/c',str(w/'build.cmd')],capture_output=True,text=True);assert p.returncode==0,p.stdout+p.stderr
p=subprocess.run([str(w/'test.exe')],capture_output=True,text=True,cwd=w);assert p.returncode==0,p.stdout+p.stderr
r=dict(result='PASS',cases=int(p.stdout),actual_production_headers_executed=True,menu_all_rows_both_languages=True,vsync_failed_apply_retried=True,hidden_hud_has_no_upload=True,frameskip_only_output=True,menu_never_skipped=True,aa_off_preserves_fsr=True,fsr_diagnostic_preserves_aa=True,hardware_performance_verified=False,auto_fps_toggle_and_reset=True)
r['source_sha256']={n:hashlib.sha256((root/'game/ports/switch/graphics'/n).read_bytes()).hexdigest() for n in ('overlay_state.inc','overlay_draw.inc','overlay_geometry.inc','display_interval.inc')}
(root/'reports/display-controls-host-0.150.json').write_text(json.dumps(r,indent=2));print(json.dumps(r,indent=2))
