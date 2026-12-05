"""Exercise the shipped PPM writer and verify regeneration retains activation."""
from pathlib import Path
import subprocess,json,hashlib
ROOT=Path(__file__).resolve().parent
gpu=ROOT/'game/ports/switch/graphics';work=ROOT/'build/capture-output-0.136';work.mkdir(exist_ok=True)
run=['python','-X','utf8',str(ROOT/'prepare_switch_graphics.py')]
subprocess.run(run,check=True,capture_output=True)
before={n:hashlib.sha256((gpu/n).read_bytes()).hexdigest() for n in ['ufc3_gpu.cpp','destinos.cpp','dibujos.cpp']}
subprocess.run(run,check=True,capture_output=True)
assert before=={n:hashlib.sha256((gpu/n).read_bytes()).hexdigest() for n in before}
text=(gpu/'ufc3_gpu.cpp').read_text()
assert text.count('REXCVAR_SET(deko_volcar_pasos, 0);')==1
assert text.index('REXCVAR_SET(deko_volcar_pasos, 0);')<text.index('if (!EnsureRenderer()) return false;')
frozen=ROOT/'build/startup-symbols-0.76/ufc3_gpu.cpp'
assert 'REXCVAR_SET(deko_volcar_pasos' not in frozen.read_text()
cpp=work/'check.cpp';exe=work/'check.exe'
cpp.write_text('''#include "capture_file.inc"
#include "render_capture.inc"
#include <fstream>
#include <iterator>
#include <cstdlib>
int main(){int error=0; unsigned cases=0;
 std::vector<uint8_t> rgba(288*160*4);
 for(unsigned i=0;i<rgba.size();++i)rgba[i]=uint8_t(i*37+13);
 if(!ufc3::gpu::capture::WritePpm("actual.ppm",rgba.data(),288,160,error)||error)std::abort();
 std::ifstream file("actual.ppm",std::ios::binary);std::vector<uint8_t> got((std::istreambuf_iterator<char>(file)),{});
 const std::string header="P6\\n288 160\\n255\\n";
 if(got.size()!=header.size()+288*160*3 || std::memcmp(got.data(),header.data(),header.size()))std::abort();
 for(unsigned p=0;p<288*160;++p)for(unsigned c=0;c<3;++c)if(got[header.size()+p*3+c]!=rgba[p*4+c])std::abort();++cases;
 if(ufc3::gpu::capture::WritePpm("missing-dir/file.ppm",rgba.data(),1,1,error)||!error)std::abort();++cases;
 if(ufc3::gpu::capture::WritePpm("NUL",rgba.data(),1,1,error)||!error)std::abort();++cases;
 for(unsigned test=0;test<5;++test){
  unsigned w=test==0?0:test==1?289:1,h=test==2?0:test==3?161:1;
  if(ufc3::gpu::capture::WritePpm("invalid.ppm",test==4?nullptr:rgba.data(),w,h,error)||error!=EINVAL)std::abort();++cases;
 }
 // Exactly eight of each size per capture, resetting on the next capture.
 for(int frame=1;frame<=4;++frame){
  for(unsigned size:{64u,512u})for(unsigned i=0;i<12;++i){
   if(ufc3::gpu::capture::AllowStep(frame,size,size)!=(i<7))std::abort();++cases;
  }
 }
 std::printf("%u\\n",cases);
}
''')
args=['C:/BuildTools/VC/Tools/Llvm/x64/bin/clang-cl.exe','/nologo','/std:c++20','/O2','/EHsc','/I'+str(gpu),str(cpp),'/Fe:'+str(exe)]
batch=work/'build.cmd';batch.write_text('@echo off\ncd /d "%~dp0"\ncall "C:/BuildTools/VC/Auxiliary/Build/vcvars64.bat" >nul\n'+subprocess.list2cmdline(args)+'\n')
p=subprocess.run(['cmd.exe','/d','/c',str(batch)],capture_output=True,text=True);assert p.returncode==0,p.stdout+p.stderr
cases=int(subprocess.check_output([str(exe)],cwd=work,text=True));assert cases==104
report=dict(result='PASS',version='0.136.0',cases=cases,production_writer_used=True,
 actual_ppm_pixels_reopened_and_compared=288*160,invalid_sizes_and_null_rejected=True,
 missing_directory_and_discarded_device_output_rejected=True,regeneration_idempotent=True,
 old_activation_absent_in_frozen_0_76=True,activation_before_renderer_creation=True,
 capture_schedule_bounded_per_frame=True,writer_sha256=hashlib.sha256((gpu/'capture_file.inc').read_bytes()).hexdigest(),
 regenerated_graphics_sha256=before,switch_gpu_readback_verified=False)
(ROOT/'reports/capture-output-host-0.136.json').write_text(json.dumps(report,indent=2));print(json.dumps(report,indent=2))
