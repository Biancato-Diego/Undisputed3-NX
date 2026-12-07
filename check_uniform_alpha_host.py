"""Exercise the production material predicate and actual specialization block."""
from pathlib import Path
import hashlib,json,re,subprocess
ROOT=Path(__file__).resolve().parent;WORK=ROOT/'build/uniform-alpha-host';WORK.mkdir(exist_ok=True)
draw=(ROOT/'game/ports/switch/graphics/dibujos.cpp').read_text()
a=draw.index('  if(ps && (especializacion&2u) &&');b=draw.index('  // nfsmw_nativo_sin_desenfoque:',a);body=draw[a:b]
proof=json.loads((ROOT/'reports/uniform-alpha-compiler-0.136.json').read_text())
rows=proof['materials']
cpp=r'''
#include <cstdio>
#include <cstdlib>
#include <vector>
#include <limits>
#include "uniform_alpha.inc"
using namespace ufc3::gpu::uniform_alpha;
uint64_t checks=0;void check(bool yes){++checks;if(!yes){printf("failure %llu\n",(unsigned long long)checks);std::abort();}}
struct Shader{uint32_t numero,kills=1,salidas=1;uint64_t hash;};
struct Info{uint64_t huella;};Info InfoDe(const Shader& s){return {s.hash};}
bool reference(unsigned op,float a,float b){switch(op){case 0:return false;case 1:return a<b;case 2:return a==b;case 3:return a<=b;case 4:return a>b;case 5:return a!=b;case 6:return a>=b;default:return true;}}
unsigned specialize(Shader* ps,uint32_t* r,unsigned funcion_alfa,float umbral_alfa,uint64_t& uniform_alpha_draws_){
 constexpr unsigned kRegConstantesPs=0,kSpecFuncionAlfaDesplazamiento=16;
 uint32_t especializacion=0x800002u|(funcion_alfa<<16);
 uint32_t especializacion_ps=especializacion;
'''+body+r'''
 if(especializacion_ps!=especializacion)++uniform_alpha_draws_;
 return especializacion_ps;
}
int main(){
 check(!Find(527,UINT64_C(0x7BF81E0D4A3DAB51)));
 const float inf=std::numeric_limits<float>::infinity(),nan=std::numeric_limits<float>::quiet_NaN(),sub=std::numeric_limits<float>::denorm_min();
 const float values[]={-inf,-2,-1,-.5f,-0.f,0.f,.125f,.5f,1,2,inf,nan,sub,-sub};
 struct Row{uint32_t id;uint64_t hash;uint32_t word;};Row rows[]={
'''
for row in rows:cpp+='{'+f'{row["index"]},UINT64_C(0x{row["hash"]}),{row["alpha_word"]}'+'},\n'
cpp+=r'''};
 for(const auto& m:rows){
  check(Find(m.id,m.hash)&&!Find(m.id,m.hash^1)&&!Find(999,m.hash));
  for(unsigned op=0;op<8;++op)for(float a:values)for(float b:values){
   check(Pass(op,a,b)==reference(op,a,b));
   uint32_t constants[1024]{};std::memcpy(constants+m.word,&a,4);
   const bool good=std::isfinite(a)&&std::isfinite(b)&&std::fpclassify(a)!=FP_SUBNORMAL&&std::fpclassify(b)!=FP_SUBNORMAL&&reference(op,a,b);
   check(Elide(m.id,m.hash,1,1,constants,op,b)==good);
   check(!Elide(m.id,m.hash,2,1,constants,op,b));
   check(!Elide(m.id,m.hash,1,0x11,constants,op,b));
   check(!Elide(m.id,m.hash^1,1,1,constants,op,b));
   check(!Elide(m.id,m.hash,1,1,nullptr,op,b));
   Shader s{m.id,1,1,m.hash};uint64_t count=0;
   const unsigned result=specialize(&s,constants,op,b,count);
   check(result==(good?0x800000u:(0x800002u|(op<<16)))&&count==unsigned(good));
   s.kills=2;count=0;check(specialize(&s,constants,op,b,count)==(0x800002u|(op<<16))&&!count);
  }
 }
 uint64_t count=0;uint32_t c[1024]{};check(specialize(nullptr,c,4,0,count)==0x840002u&&!count);
 printf("%llu\n",(unsigned long long)checks);
}
'''
(WORK/'test.cpp').write_text(cpp)
cmd=['C:/BuildTools/VC/Tools/Llvm/x64/bin/clang-cl.exe','/nologo','/std:c++20','/O2','/EHsc','/I'+str(ROOT/'game/ports/switch/graphics'),str(WORK/'test.cpp'),'/Fe:'+str(WORK/'test.exe')]
(WORK/'build.cmd').write_text('@echo off\ncd /d "%~dp0"\ncall "C:/BuildTools/VC/Auxiliary/Build/vcvars64.bat" >nul\n'+subprocess.list2cmdline(cmd)+'\n')
p=subprocess.run(['cmd.exe','/d','/c',str(WORK/'build.cmd')],capture_output=True,text=True);assert p.returncode==0,p.stdout+p.stderr
p=subprocess.run([str(WORK/'test.exe')],capture_output=True,text=True);assert p.returncode==0,p.stdout+p.stderr
assert 'if(!fs)fs=ps?ShaderDe(*ps,especializacion,0,variante_ps)' in draw
assert 'compilador_.Encolar(false,code.glsl' in draw
assert 'std::weak_ptr<Bandeja> mailbox=bandeja_' in draw
assert 'control_profundidad =' not in body and 'kVarianteZTemprana' not in body
paths=['prepare_uniform_alpha.py','compile_uniform_alpha.py','game/ports/switch/graphics/uniform_alpha.inc','game/ports/switch/graphics/uniform_alpha_programs.inc','game/ports/switch/graphics/dibujos.cpp']
report=dict(result='PASS',checks=int(p.stdout),materials=len(rows),production_specialization_block_executed=True,nonuniform_and_unknown_preserved=True,exceptional_operands_fall_back=True,depth_stencil_state_unchanged=True,patched_runtime_compiler=True,original_fallback_until_ready=True,sources={n:hashlib.sha256((ROOT/n).read_bytes()).hexdigest()for n in paths},hardware_gain_verified=False)
(ROOT/'reports/uniform-alpha-host-0.150.json').write_text(json.dumps(report,indent=2));print(json.dumps(report,indent=2))
