"""Execute the generated material capture block with independent raw-word expectations."""
from pathlib import Path
import subprocess,json,hashlib
r=Path(__file__).resolve().parent;w=r/'build/material-snapshots-0124';w.mkdir(exist_ok=True)
s=(r/'game/ports/switch/graphics/dibujos.cpp').read_text();a=s.index('    if(volcando_captura_ && ps){');b=s.index('    if (volcando_captura_) {\n      std::string linea',a);block=s[a:b]
cpp=r'''
#include "material_capture.inc"
#include <vector>
#include <string>
#include <cstdio>
#include <cstdlib>
namespace fmt{template<class...A>std::string format(const char*f,A...){return f;}}
namespace gr{constexpr unsigned XE_GPU_REG_RB_COLORCONTROL=2290,XE_GPU_REG_RB_DEPTHCONTROL=2291;}
constexpr unsigned kRegConstantesPs=0,kRegConstantesVs=1024,kRegBooleanos=2048,kRegFetch=2088;
struct SamplerShader{unsigned registro;};struct Info{unsigned numero;std::vector<SamplerShader>samplers;};
struct Capture{int volcando_captura_=1;Info*ps;struct{Info*vs;}p;uint32_t*r;std::vector<std::string>volcado_dibujos_;
void Draw(){
'''+block+r'''
}};
void check(bool b){if(!b)std::abort();}
std::string words(const uint32_t*p,unsigned n){std::string s;char h[10];for(unsigned i=0;i<n;++i){std::snprintf(h,sizeof(h),"%08X,",p[i]);s+=h;}return s;}
int main(){unsigned cases=0;uint32_t regs[2300];for(unsigned i=0;i<2300;++i)regs[i]=0xAB000000+i;
Info ps{266,{{0},{3},{12}}},vs{99,{}};Capture c{1,&ps,{&vs},regs};c.Draw();check(c.volcado_dibujos_.size()==1);++cases;
auto text=c.volcado_dibujos_[0];
for(auto pair:{std::pair{"constants=",kRegConstantesPs},std::pair{"vs-constants=",kRegConstantesVs}}){
 auto at=text.find(pair.first);check(at!=std::string::npos);at+=std::char_traits<char>::length(pair.first);
 check(text.substr(at,1024*9)==words(regs+pair.second,1024));cases+=1024;
}
for(auto pair:{std::pair{"bool-loop=",std::pair{kRegBooleanos,40u}},std::pair{"all-fetch=",std::pair{kRegFetch,192u}}}){
auto at=text.find(pair.first);check(at!=std::string::npos);at+=std::char_traits<char>::length(pair.first);
check(text.substr(at,pair.second.second*9)==words(regs+pair.second.first,pair.second.second));cases+=pair.second.second;
}
c.Draw();check(c.volcado_dibujos_.size()==1);++cases;
for(unsigned i=1;i<200;++i){regs[kRegFetch]=i;c.Draw();check(c.volcado_dibujos_.size()==i+1);++cases;}
for(unsigned i=200;i<1000;++i){regs[kRegFetch]=i;c.Draw();}
size_t bytes=0;for(auto&line:c.volcado_dibujos_)bytes+=line.size();check(bytes<=8*1024*1024&&c.volcado_dibujos_.size()<=512&&c.volcado_dibujos_.size()>48);++cases;
c.volcando_captura_=2;c.volcado_dibujos_.clear();c.Draw();check(c.volcado_dibujos_.size()==1);++cases;
c.volcando_captura_=0;++regs[kRegBooleanos];c.Draw();check(c.volcado_dibujos_.size()==1);++cases;
c.volcando_captura_=3;c.volcado_dibujos_.clear();ps.numero=345;vs.numero=262;
for(unsigned i=0;i<1000;++i){regs[kRegFetch]=10000+i;c.Draw();}
auto regular=c.volcado_dibujos_.size();check(regular>48&&regular<=512);
ps.numero=126;vs.numero=303;c.Draw();check(c.volcado_dibujos_.size()==regular+1);++cases;
printf("%u\n",cases);
}
'''
(w/'test.cpp').write_text(cpp)
args=['C:/BuildTools/VC/Tools/Llvm/x64/bin/clang-cl.exe','/nologo','/std:c++20','/EHsc','/O2','/I'+str(r/'game/ports/switch/graphics'),str(w/'test.cpp'),'/Fe:'+str(w/'test.exe')]
(w/'build.cmd').write_text('@echo off\ncd /d "%~dp0"\ncall "C:/BuildTools/VC/Auxiliary/Build/vcvars64.bat" >nul\n'+subprocess.list2cmdline(args)+'\n')
p=subprocess.run(['cmd.exe','/d','/c',str(w/'build.cmd')],capture_output=True,text=True);assert p.returncode==0,p.stdout+p.stderr
p=subprocess.run([str(w/'test.exe')],capture_output=True,text=True);assert p.returncode==0,p.stdout+p.stderr
d=dict(result='PASS',version='0.124',cases=int(p.stdout),generated_capture_block_executed=True,raw_ps_vs_bools_fetch_verified=True,first200_materials_preserved=True,actor_reserved_after_regular_budget_full=True,duplicate_suppressed=True,frame_reset_preserved=True,disabled_capture_has_no_output=True,limits_pairs=1024,limits_bytes=16777216,block_sha256=hashlib.sha256(block.encode()).hexdigest(),hardware_material_output_verified=False)
(r/'reports/material-snapshots-host-0.124.json').write_text(json.dumps(d,indent=2));print(json.dumps(d,indent=2))
