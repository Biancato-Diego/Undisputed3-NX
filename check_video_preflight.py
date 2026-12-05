"""Regression: execute both production video-mode exports against startup checks."""
from pathlib import Path
import subprocess,json,hashlib
root=Path(__file__).resolve().parent;work=root/'build/video-preflight-094';work.mkdir(exist_ok=True)
def function(text,signature):
 a=text.index(signature);brace=text.index('{',a);end=brace+1;depth=1
 while depth:
  depth+=(text[end]=='{')-(text[end]=='}');end+=1
 return text[a:end]
native=(root/'game/ports/switch/graphics/xboxkrnl_video_native.cpp').read_text()
xam=(root/'game/ports/switch/video_mode_switch.cpp').read_text()
exports='\n'.join(function(native,s) for s in ['uint32_t GetConfiguredVideoModeWidth()', 'uint32_t GetConfiguredVideoModeHeight()', 'float GetConfiguredVideoModeRefreshRate()', 'void VdQueryVideoMode(X_VIDEO_MODE*', 'u32 VdQueryVideoFlags_entry()'])
exports+='\n'+function(xam,'void XGetVideoMode_entry(').replace('system::X_VIDEO_MODE','X_VIDEO_MODE')
config=(root/'game/ports/switch/graphics/video_config.inc').read_text()
(work/'video_config.inc').write_text(config.replace('sdmc:/switch/ufc3/video540.flag','video540.flag'))
cpp='''#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <bit>
#include <array>
#include <intrin.h>
#include "video_preflight.inc"
#include "video_config.inc"
using u32=uint32_t;
template<class T>struct BE {
 uint32_t bits{};
 BE& operator=(T v){bits=_byteswap_ulong(std::bit_cast<uint32_t>(v));return *this;}
 operator T()const{return std::bit_cast<T>(uint32_t(_byteswap_ulong(bits)));}
};
struct X_VIDEO_MODE {
 BE<uint32_t> display_width,display_height,is_interlaced,is_widescreen,is_hi_def;
 BE<float> refresh_rate;
 BE<uint32_t> video_standard,unknown_0x8a,unknown_0x01,reserved[3];
};
static_assert(sizeof(X_VIDEO_MODE)==48);
template<class T>struct ppc_ptr_t {
 T* p;bool operator!()const{return !p;}T& operator*(){return *p;}T* operator->(){return p;}
};
void check(bool b){if(!b)std::abort();}
'''+exports+'''
int main(int argc,char**){
 const bool low=argc>1;check(ufc3::gpu::video::Startup540()==low);
 struct {uint32_t a;X_VIDEO_MODE mode;uint32_t b;} x{0x12345678,{},0x87654321},v=x;
 XGetVideoMode_entry(ppc_ptr_t<X_VIDEO_MODE>{&x.mode});XGetVideoMode_entry(ppc_ptr_t<X_VIDEO_MODE>{nullptr});
 VdQueryVideoMode(&v.mode);check(VdQueryVideoFlags_entry()==3);
 check(x.a==0x12345678&&x.b==0x87654321&&v.a==x.a&&v.b==x.b);
 check(std::memcmp(&x.mode,&v.mode,48)==0);
 std::array<BE<uint32_t>,12> words;std::memcpy(words.data(),&x.mode,48);
 check(ufc3::video_check::MatchesMode(words.data(),low));
 check(!ufc3::video_check::MatchesMode(words.data(),!low));
 // Reproduce0.93: the old720p-only expectations reject the actual540p export.
 check(ufc3::video_check::MatchesMode(words.data(),false)==!low);
 unsigned changes=0;
 for(unsigned i=0;i<12;++i)for(unsigned bit=0;bit<32;++bit){
  words[i].bits^=1u<<bit;check(!ufc3::video_check::MatchesMode(words.data(),low));words[i].bits^=1u<<bit;++changes;
 }
 const uint32_t packed=(uint32_t(v.mode.display_width)<<16)|uint32_t(v.mode.display_height);
 check(ufc3::video_check::MatchesDisplay(packed,packed,low));check(!ufc3::video_check::MatchesDisplay(packed,packed,!low));
 for(unsigned bit=0;bit<32;++bit){check(!ufc3::video_check::MatchesDisplay(packed^(1u<<bit),packed,low));check(!ufc3::video_check::MatchesDisplay(packed,packed^(1u<<bit),low));}
 std::printf("%u\\n",changes);
}
'''
(work/'test.cpp').write_text(cpp)
args=['C:/BuildTools/VC/Tools/Llvm/x64/bin/clang-cl.exe','/nologo','/std:c++20','/EHsc','/O2','/I'+str(root/'runtime'),str(work/'test.cpp'),'/Fe:'+str(work/'test.exe')]
(work/'build.cmd').write_text('@echo off\ncd /d "%~dp0"\ncall "C:/BuildTools/VC/Auxiliary/Build/vcvars64.bat" >nul\n'+subprocess.list2cmdline(args)+'\n')
p=subprocess.run(['cmd.exe','/d','/c',str(work/'build.cmd')],capture_output=True,text=True);assert p.returncode==0,p.stdout+p.stderr
flag=work/'video540.flag';flag.unlink(missing_ok=True)
cases=int(subprocess.check_output([str(work/'test.exe')],cwd=work,text=True))
flag.write_text('540');cases+=int(subprocess.check_output([str(work/'test.exe'),'540'],cwd=work,text=True));flag.unlink()
probe=(root/'runtime/startup_probe_main.cpp').read_text()
assert probe.count('video_check::MatchesMode(')==2 and probe.count('video_check::MatchesDisplay(')==1
assert 'guest 720p display fields' not in probe and 'constexpr uint32_t expected[] = {1280, 720' not in probe
assert 'uint32_t(words[3]) == 0xA55AA55A' in probe and 'ctx.r3.u32 == 3 && okay' in probe
r=dict(result='PASS',version='0.94.0',modes_tested=[540,720],production_mode_exports_executed=True,big_endian_video_layout_checked=True,mode_field_mutations_rejected=cases,display_field_mutations_rejected=128,old_720_only_failure_reproduced=True,selected_mode_required=True,output_canaries_preserved=True,switch_startup_verified=False,helper_sha256=hashlib.sha256((root/'runtime/video_preflight.inc').read_bytes()).hexdigest())
(root/'reports/video-preflight-host-0.94.json').write_text(json.dumps(r,indent=2));print(json.dumps(r,indent=2))
