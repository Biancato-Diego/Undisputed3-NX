"""Differential execution of original vs optimized production state blocks."""
from pathlib import Path
import argparse,hashlib,json,re,struct,subprocess
p=argparse.ArgumentParser();p.add_argument('--version',default='0.143');version=p.parse_args().version
r=Path(__file__).resolve().parent;w=r/'build/fixed-state-host';w.mkdir(exist_ok=True)
src=(r/'game/ports/switch/graphics/dibujos.cpp').read_text()
a=src.index('  // Exact decoded-state reuse.');b=src.index('  {\n    const float mezcla_constante[4]',a)
new=src[a:b]
a0=new.index('  // --- Fixed state, each block only when it changes');b0=new.index('    fixed_state_cache_.Remember(',a0)
old='  bool repetible=true;\n'+new[a0:b0]
baseline=(r/'build/startup-symbols-0.142/dibujos.cpp').read_text()
ba=baseline.index('  // --- Fixed state, each block only when it changes')
bb=baseline.index('  {\n    const float mezcla_constante[4]',ba)
assert baseline[ba:bb].replace('  bool repetible = true;','  repetible = true;')==new[a0:b0]
helpers=src[src.index('DkBlendFactor FactorDe('):src.index('uint32_t CodigoRemapeo(')] if 'uint32_t CodigoRemapeo(' in src else ''
# Bound helper extraction by the end of Ceros(), independent of following code.
a0=src.index('DkBlendFactor FactorDe(');b0=src.index('\n}',src.index('T Ceros()',a0))+2;helpers=src[a0:b0]
prefix=r'''
#include <deko3d.h>
#include "fixed_state_cache.inc"
#include <vector>
#include <array>
#include <cstring>
#include <cstdio>
#include <cstdlib>
#include <random>
#include <fstream>
std::vector<uint8_t> trace;
template<class T>void record(unsigned op,const T& v){auto p=(const uint8_t*)&v;trace.push_back(uint8_t(op));trace.insert(trace.end(),p,p+sizeof(v));}
extern "C" {
void dkCmdBufBindRasterizerState(DkCmdBuf,const DkRasterizerState* p){record(1,*p);}
void dkCmdBufBindColorState(DkCmdBuf,const DkColorState* p){record(2,*p);}
void dkCmdBufBindColorWriteState(DkCmdBuf,const DkColorWriteState* p){record(3,*p);}
void dkCmdBufBindBlendStates(DkCmdBuf,uint32_t id,const DkBlendState* p,uint32_t n){record(4,id);record(5,n);for(unsigned i=0;i<n;++i)record(6,p[i]);}
void dkCmdBufBindDepthStencilState(DkCmdBuf,const DkDepthStencilState* p){record(7,*p);}
void dkCmdBufSetStencil(DkCmdBuf,DkFace face,uint8_t mask,uint8_t ref,uint8_t cmp){std::array<uint32_t,4> a={uint32_t(face),mask,ref,cmp};record(8,a);}
}
namespace gr {enum {XE_GPU_REG_RB_STENCILREFMASK=4,XE_GPU_REG_RB_STENCILREFMASK_BF=5};}
#define REXCVAR_GET(name) (name)
bool deko_sin_estencil=false,deko_sin_prueba_profundidad=false;
constexpr unsigned kMezcla[4]={0,1,2,3};
struct G {bool valido=false;DkRasterizerState raster{};DkColorState color{};DkColorWriteState mascaras{};std::array<DkBlendState,4> mezclas{};DkDepthStencilState profundidad{};uint32_t stencil[2]{};};
struct Input {uint32_t modo_sc=0,con_sesgo=0,sin_recorte=0,solo_exportar=0,mascaras=0,presence=0,r[6]{},control_profundidad=0;};
struct Renderer {G g_;ufc3::gpu::fixed_state::Cache fixed_state_cache_;bool Run(const Input&,bool);};
'''
def method(name,body):
 return 'struct '+name+':Renderer{bool Draw(const Input& in){\n'+r'''
 const auto modo_sc=in.modo_sc,mascaras=in.mascaras,control_profundidad=in.control_profundidad;
 const bool con_sesgo=in.con_sesgo,sin_recorte=in.sin_recorte,solo_exportar=in.solo_exportar;
 const uint32_t* r=in.r;uint64_t claves[5];for(unsigned i=0;i<5;++i)claves[i]=(in.presence>>i)&1;
 DkCmdBuf cmd=nullptr;
'''+body+'\n g_.valido=true;return repetible;}};\n'
main=r'''
unsigned checks=0;
void check(bool v){++checks;if(!v){fprintf(stderr,"FAIL %u\n",checks);std::abort();}}
void pair(Old& a,New& b,Input in,bool reset){
 if(reset){a.g_.valido=false;b.g_.valido=false;}
 trace.clear();const bool ra=a.Draw(in);const auto expected=trace;
 trace.clear();const bool rb=b.Draw(in);
 check(ra==rb);check(expected==trace);check(a.g_.valido==b.g_.valido&&Iguales(a.g_.raster,b.g_.raster)&&Iguales(a.g_.color,b.g_.color)&&Iguales(a.g_.mascaras,b.g_.mascaras)&&Iguales(a.g_.mezclas,b.g_.mezclas)&&Iguales(a.g_.profundidad,b.g_.profundidad)&&Iguales(a.g_.stencil,b.g_.stencil));
}
int main(int argc,char**argv){
 check(argc==3);const unsigned options=unsigned(std::atoi(argv[2]));deko_sin_estencil=options&1;deko_sin_prueba_profundidad=options&2;
 Old a;New b;Input in;in.mascaras=15;in.presence=17;in.control_profundidad=0x708736;in.r[0]=0x10001;
 pair(a,b,in,true);for(unsigned n=0;n<1000;++n)pair(a,b,in,false);check(b.fixed_state_cache_.hits==1000);
 // Every key word independently invalidates. State invalidation forces rebuild
 // even when every input remains unchanged (copy/output/pass boundaries).
 for(unsigned k=0;k<13;++k){Input q=in;
  switch(k){case 0:q.modo_sc^=7;break;case 1:q.con_sesgo^=1;break;case 2:q.sin_recorte^=1;break;case 3:q.solo_exportar^=1;break;
   case 4:q.mascaras^=0xF0;break;case 5:q.presence^=2;break;case 6:case 7:case 8:case 9:q.r[k-6]^=0x123451;break;
   case 10:q.control_profundidad^=0x80;break;case 11:q.r[4]^=0x010203;break;case 12:q.r[5]^=0x040506;break;}
  pair(a,b,in,false);auto misses=b.fixed_state_cache_.misses;pair(a,b,q,false);check(b.fixed_state_cache_.misses==misses+1);
 }
 for(unsigned n=0;n<128;++n)pair(a,b,in,true);
 std::mt19937 rng(143);
 for(unsigned n=0;n<30000;++n){if(n%4==0){in.modo_sc=rng();in.con_sesgo=rng()%2;in.sin_recorte=rng()%2;in.solo_exportar=rng()%2;in.mascaras=rng();in.presence=rng()%32;in.control_profundidad=rng();for(auto& v:in.r)v=rng();}
  pair(a,b,in,n%37==0);
 }
 // Captured blend/depth/mask/surface fields; unavailable fields kept explicit
 // fixtures. These are not complete captured register traces.
 std::ifstream f(argv[1],std::ios::binary);unsigned captured=0;
 while(f.read((char*)&in,sizeof(in))){pair(a,b,in,false);pair(a,b,in,false);++captured;}
 printf("%u %u %llu %llu\n",checks,captured,(unsigned long long)b.fixed_state_cache_.hits,(unsigned long long)b.fixed_state_cache_.misses);
}
'''
(w/'test.cpp').write_text(prefix+helpers+method('Old',old)+method('New',new)+main)
fixture=bytearray();capture_count=0
for path in sorted((r/'reports/hardware-0.142-received').glob('draws_c*.txt')):
 for line in path.read_text().splitlines():
  m=re.search(r'^  d PS n\d+ VS n\d+ .*?mezcla ([0-9A-Fa-f]+).*?mascaras ([0-9A-Fa-f]+) z ([0-9A-Fa-f]+).*?rt0=([0-9A-Fa-f]+)/f\d+ z0=([0-9A-Fa-f]+)/f\d+',line)
  if not m:continue
  blend,mask,depth,colorbase,zbase=[int(x,16) for x in m.groups()]
  # RT0 is present in these rendered capture fixtures; depth presence is
  # explicit in original depth/stencil control, independent of base zero.
  presence=1|(16 if depth&3 else 0)
  fixture+=struct.pack('<13I',0,0,0,0,mask,presence,blend,0x10001,0x10001,0x10001,0,0,depth);capture_count+=1
(w/'captured.bin').write_bytes(fixture);assert capture_count>1000
args=['C:/BuildTools/VC/Tools/Llvm/x64/bin/clang-cl.exe','/nologo','/std:c++20','/EHsc','/O2','/I'+str(r/'game/ports/switch/graphics'),'/IC:/devkitPro/libnx/include','test.cpp','/Fe:test.exe']
cmd=w/'build.cmd';cmd.write_text('@echo off\ncd /d "%~dp0"\ncall "C:/BuildTools/VC/Auxiliary/Build/vcvars64.bat" >nul\n'+subprocess.list2cmdline(args)+'\n')
proc=subprocess.run(['cmd.exe','/d','/c',str(cmd)],capture_output=True,text=True);assert proc.returncode==0,proc.stdout+proc.stderr
runs=[]
for options in range(4):
 proc=subprocess.run([str(w/'test.exe'),str(w/'captured.bin'),str(options)],capture_output=True,text=True);assert proc.returncode==0,proc.stdout+proc.stderr
 checks,captured,hits,misses=map(int,proc.stdout.split());assert captured==capture_count
 runs.append(dict(options=options,checks=checks,cache_hits=hits,decoded_draws=misses))
report=dict(result='PASS',version=version+'.0',checks=sum(x['checks'] for x in runs),captured_partial_state_fixtures=captured,random_and_repeated_draws_per_configuration=31000,diagnostic_configurations=4,runs=runs,production_blocks_executed=True,exact_gpu_command_trace=True,repeatability_result_preserved=True,copy_and_pass_invalidation_tested=True,all_thirteen_key_words_tested=True,captured_fixtures_not_full_register_trace=True,hardware_gain_verified=False,files={str(path.relative_to(r)):hashlib.sha256(path.read_bytes()).hexdigest() for path in [r/'prepare_fixed_state_cache.py',r/'game/ports/switch/graphics/fixed_state_cache.inc',r/'game/ports/switch/graphics/dibujos.cpp',r/'game/ports/switch/graphics/include/rex/x360/deko/render.h']})
report['decode_body_identical_to_frozen_0142']=True
(r/f'reports/fixed-state-cache-host-{version}.json').write_text(json.dumps(report,indent=2));print(json.dumps(report,indent=2))
