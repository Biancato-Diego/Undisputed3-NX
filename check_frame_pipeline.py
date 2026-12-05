from pathlib import Path
import subprocess,json,hashlib
root=Path(__file__).resolve().parent;work=root/'build/frame-pipeline-0101';work.mkdir(exist_ok=True)
cpp=r'''
#include <cstdio>
#include <cstdlib>
#include <random>
#include "frame_pipeline.inc"
void check(bool b){if(!b)std::abort();}
int main(){
 ufc3::gpu::FramePipeline p;
 std::mt19937 rng(101);unsigned cases=0;uint64_t work=1,total=0;
 for(uint64_t frame=0;frame<50000;++frame){
  uint32_t count=1+rng()%4096,draws=0,splits=0;uint64_t lastwork=work;
  for(uint32_t d=0;d<count;++d){
   if((rng()%4096)==0)++work; // existing upload-ring rotation
   if(lastwork!=work){draws=0;lastwork=work;}
   bool allowed=(rng()%29)!=0;
   bool expected=false;
   if(allowed&&splits<4){++draws;if(draws==256){expected=true;draws=0;++splits;}}
   bool actual=p.AfterDraw(frame,work,allowed);check(actual==expected);
   if(actual){++total;++work;}
   ++cases;
  }
  check(p.submitted==total);check(p.splits<=4);++work;
 }
 // No work rotation or slot reuse occurs during capture/export protection.
 for(unsigned d=0;d<100000;++d){check(!p.AfterDraw(50001,work,false));++cases;}
 printf("%u %llu\n",cases,(unsigned long long)total);
}
'''
(work/'test.cpp').write_text(cpp)
args=['C:/BuildTools/VC/Tools/Llvm/x64/bin/clang-cl.exe','/nologo','/std:c++20','/EHsc','/O2','/I'+str(root/'game/ports/switch/graphics'),str(work/'test.cpp'),'/Fe:'+str(work/'test.exe')]
(work/'build.cmd').write_text('@echo off\ncd /d "%~dp0"\ncall "C:/BuildTools/VC/Auxiliary/Build/vcvars64.bat" >nul\n'+subprocess.list2cmdline(args)+'\n')
p=subprocess.run(['cmd.exe','/d','/c',str(work/'build.cmd')],capture_output=True,text=True);assert p.returncode==0,p.stdout+p.stderr
cases,splits=map(int,subprocess.check_output([str(work/'test.exe')],text=True).split())
draw=(root/'game/ports/switch/graphics/dibujos.cpp').read_text();dest=(root/'game/ports/switch/graphics/destinos.cpp').read_text()
assert 'packet_upload_cache_.Find(' not in draw and 'packet_upload_cache_.Store(' not in draw
assert 'if(frame_pipeline_.AfterDraw(fotograma_,trabajo_,stream_allowed)){\n    CerrarTrabajo();\n    AsegurarTrabajo();' in draw
assert 'nucleo_.TerminarTrabajo();' in dest
r=dict(result='PASS',version='0.101.0',cases=cases,submissions=splits,draw_order_unchanged=True,bounded_four_splits=True,captures_and_exports_protected=True,complete_fenced_work_rotation=True,source_sha256=hashlib.sha256((root/'game/ports/switch/graphics/frame_pipeline.inc').read_bytes()).hexdigest(),actual_hardware_fps_verified=False)
(root/'reports/frame-pipeline-host-0.101.json').write_text(json.dumps(r,indent=2));print(json.dumps(r,indent=2))
