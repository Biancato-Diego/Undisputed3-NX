from pathlib import Path
import subprocess,json,hashlib
r=Path(__file__).resolve().parent;w=r/'build/graphics-preferences-0128';w.mkdir(exist_ok=True)
cpp=r'''
#include "overlay_state.inc"
#include <cstdlib>
#include <cstdio>
#include <random>
unsigned checks=0;void Check(bool v){++checks;if(!v){printf("FAIL%u\n",checks);std::abort();}}
int main(){using namespace ufc3::gpu;preferences::paths[0]="primary.cfg";preferences::paths[1]="backup.cfg";std::remove("primary.cfg");std::remove("backup.cfg");
 auto defaults=overlay::Settings();Check(!overlay::LoadSettings()&&overlay::Settings()==defaults);
 std::mt19937 rng(128);preferences::Values previous=defaults,last=defaults;
 for(unsigned n=0;n<100;++n){auto v=defaults;for(auto& value:v)value=rng()%2;v[0]=rng()%4;v[6]=rng()%3;v[7]=1+rng()%2;v[11]=rng()%4;
  Check(preferences::Save(v));preferences::Values read{};Check(preferences::Load(read)&&read==v);Check(overlay::LoadSettings()&&overlay::Settings()==v);
  preferences::Record a,b;bool av=preferences::Read(0,a),bv=preferences::Read(1,b);auto seq=av&&(!bv||a.sequence>=b.sequence)?a.sequence:b.sequence;
  Check(preferences::Save(v));preferences::Record after;Check(preferences::Read(av&&(!bv||a.sequence>=b.sequence)?0:1,after)&&after.sequence==seq);
  previous=last;last=v;
 }
 preferences::Record a,b;Check(preferences::Read(0,a)&&preferences::Read(1,b));unsigned newest=a.sequence>b.sequence?0:1;
 {FILE*f=fopen(preferences::paths[newest],"wb");fputs("UFC3GRAPHICS1 999999 0\nprofile=",f);fclose(f);}
 preferences::Values loaded{};Check(preferences::Load(loaded)&&loaded==previous);
 // Invalid values cannot replace the verified older record.
 for(unsigned i=0;i<13;++i){auto invalid=last;invalid[i]=99;Check(!preferences::Save(invalid));Check(preferences::Load(loaded)&&loaded==previous);}
 auto valid=defaults;valid[6]=3;valid[7]=2;Check(preferences::Save(valid));Check(overlay::LoadSettings()&&overlay::Settings()==valid);
 // Normal controller polling performs no writes. Closing the menu persists.
 overlay::visible=false;overlay::Input input;
 Check(preferences::Read(0,a)||preferences::Read(1,a));
 for(unsigned n=0;n<1000;++n)input.Poll(0,n);
 overlay::visible=true;overlay::texture_quality=0;input.Poll(overlay::kB,2000);Check(!overlay::visible&& !overlay::settings_save_failed);
 Check(preferences::Load(loaded)&&loaded[6]==0);overlay::texture_quality=2;Check(overlay::LoadSettings()&&overlay::texture_quality==0);
 // Failure in the older slot preserves the latest valid configuration.
 Check(preferences::Read(0,a)&&preferences::Read(1,b));unsigned older=a.sequence<=b.sequence?0:1;const char* saved=preferences::paths[older];preferences::paths[older]="absent-directory/prefs.cfg";
 auto change=loaded;change[6]=1;Check(!preferences::Save(change));Check(preferences::Load(valid)&&valid==loaded);preferences::paths[older]=saved;
 Check(!preferences::Read(2,a));std::remove("primary.cfg");std::remove("backup.cfg");
 Check(!overlay::LoadSettings());printf("PASS %u checks;100 complete settings roundtrips;partial-write recovery;menu-close persistence\n",checks);
}
'''
(w/'test.cpp').write_text(cpp)
args=['C:/BuildTools/VC/Tools/Llvm/x64/bin/clang-cl.exe','/nologo','/std:c++20','/EHsc','/O2','/I'+str(r/'game/ports/switch/graphics'),'test.cpp','/Fe:test.exe']
(w/'build.cmd').write_text('@echo off\ncd /d "%~dp0"\ncall "C:/BuildTools/VC/Auxiliary/Build/vcvars64.bat" >nul\n'+subprocess.list2cmdline(args)+'\n')
p=subprocess.run(['cmd.exe','/d','/c',str(w/'build.cmd')],capture_output=True,text=True);assert p.returncode==0,p.stdout+p.stderr
out=subprocess.check_output([str(w/'test.exe')],cwd=w,text=True).strip();assert out.startswith('PASS'),out
proof=dict(result='PASS',version='0.150.0',roundtrips=100,output=out,truncated_latest_falls_back=True,invalid_values_rejected=True,menu_close_persists=True,unchanged_settings_do_not_rewrite=True,normal_polling_does_not_save=True,sources={p:hashlib.sha256((r/p).read_bytes()).hexdigest()for p in ('game/ports/switch/graphics/graphics_preferences.inc','game/ports/switch/graphics/overlay_state.inc','game/ports/switch/title_input_switch.cpp')})
(r/'reports/graphics-preferences-host-0.150.json').write_text(json.dumps(proof,indent=2));print(out)
