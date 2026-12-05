"""Execute production timestamp accounting with fenced query-memory fixtures."""
from pathlib import Path
import subprocess,json,hashlib
r=Path(__file__).resolve().parent;w=r/'build/fsr-metrics-host';w.mkdir(exist_ok=True)
s=(r/'game/ports/switch/graphics/destinos.cpp').read_text();a=s.index('void RenderDk::LeerMarcasGpu(');b=s.index('\nbool RenderDk::CambiarDeRanura',a);body=s[a:b]
cpp=r'''
#include <vector>
#include <array>
#include <cstring>
#include <cstdint>
#include <cstdlib>
#include <cstdio>
#include "profile_sampling.inc"
constexpr uint32_t kMarcasPorRanura=1024,kGpuFin=255,kGpuCategorias=10,kGpuOtros=0,kGpuBorrados=7,kGpuHuecoEntreTrabajos=9;
namespace deko{constexpr double kNsPorUnidadGpu=1.0;}
struct Core{std::array<uint8_t,3*1024*16> bytes{};uint8_t*ConsultasCpu(){return bytes.data();}};
struct RenderDk{
 Core nucleo_;std::vector<std::vector<uint8_t>>marcas_{3};
 static constexpr uint32_t kGpuSubBorradoPase=32,kGpuSubBorrados=6,kGpuFsrPre=40,kGpuFsrEasu=41,kGpuFsrOutput=42;
 std::array<uint64_t,10>gpu_categorias_ns_{};std::array<uint64_t,6>gpu_sub_borrados_ns_{};std::array<uint64_t,3>fsr_gpu_ns_{};
 uint64_t gpu_ns_=0,gpu_trabajos_=0,marca_fin_previa_=0;
 void LeerMarcasGpu(uint32_t);
 void Set(unsigned slot,std::vector<uint8_t>cats,std::vector<uint64_t>times){marcas_[slot]=cats;for(size_t i=0;i<times.size();++i)std::memcpy(nucleo_.bytes.data()+(slot*1024+i)*16+8,&times[i],8);}
};
void check(bool x){if(!x)std::abort();}
'''
main=r'''
int main(){unsigned cases=0;
 for(unsigned slot=0;slot<3;++slot)for(unsigned n=1;n<=1000;++n){
  RenderDk r;const uint64_t base=5000000+n*1000;
  r.Set(slot,{0,40,41,42,0,255},{base,base+n,base+3*n,base+6*n,base+10*n,base+15*n});r.LeerMarcasGpu(slot);
  check(r.fsr_gpu_ns_[0]==2*n*120&&r.fsr_gpu_ns_[1]==3*n*120&&r.fsr_gpu_ns_[2]==4*n*120);
  check(r.gpu_categorias_ns_[0]==15*n*120&&r.gpu_ns_==15*n&&r.gpu_trabajos_==1&&r.marcas_[slot].empty());
  r.Set(slot,{0,255},{base+20*n,base+25*n});r.LeerMarcasGpu(slot);
  check(r.fsr_gpu_ns_[0]==2*n*120&&r.gpu_ns_==20*n&&r.gpu_trabajos_==2);
  check(r.gpu_categorias_ns_[9]==5*n);cases++;
 }
 RenderDk r;r.Set(0,{0,40},{100,200});r.LeerMarcasGpu(0);check(!r.gpu_trabajos_&&r.marcas_[0].empty());++cases;
 r.Set(0,{0,40,41,42,255},{100,200,150,400,600});r.LeerMarcasGpu(0);check(!r.fsr_gpu_ns_[0]&&r.fsr_gpu_ns_[1]==250*120&&r.fsr_gpu_ns_[2]==200*120);++cases;
 printf("%u\n",cases);
}
'''
(w/'test.cpp').write_text(cpp+body+main)
args=['C:/BuildTools/VC/Tools/Llvm/x64/bin/clang-cl.exe','/nologo','/std:c++20','/EHsc','/O2','/I'+str(r/'game/ports/switch/graphics'),str(w/'test.cpp'),'/Fe:'+str(w/'test.exe')]
(w/'build.cmd').write_text('@echo off\ncd /d "%~dp0"\ncall "C:/BuildTools/VC/Auxiliary/Build/vcvars64.bat" >nul\n'+subprocess.list2cmdline(args)+'\n')
p=subprocess.run(['cmd.exe','/d','/c',str(w/'build.cmd')],capture_output=True,text=True);assert not p.returncode,p.stdout+p.stderr
p=subprocess.run([str(w/'test.exe')],capture_output=True,text=True);assert not p.returncode,p.stdout+p.stderr
proof=dict(result='PASS',cases=int(p.stdout),production_timestamp_accounting_executed=True,all_three_fenced_slots=True,fsr_included_in_other_not_double_counted=True,unsampled_total_not_scaled=True,incomplete_or_backward_reports_guarded=True,source_sha256=hashlib.sha256((r/'game/ports/switch/graphics/destinos.cpp').read_bytes()).hexdigest(),hardware_cost_verified=False)
(r/'reports/fsr-metrics-host-0.136.json').write_text(json.dumps(proof,indent=2));print(json.dumps(proof,indent=2))
