"""Sample FSR stages with the existing fenced timestamp ring, not a new readback."""
from prepare_material_formats import once

def header(t):
 return once(t,'  uint64_t marca_fin_previa_ = 0;',"  static constexpr uint32_t kGpuFsrPre=40,kGpuFsrEasu=41,kGpuFsrOutput=42;\n  std::array<uint64_t,3> fsr_gpu_ns_{},informe_fsr_gpu_ns_{};\n  uint32_t fsr_input_w_=0,fsr_input_h_=0,fsr_output_w_=0,fsr_output_h_=0,fsr_mode_=0;\n  bool fsr_active_=false;\n  uint64_t marca_fin_previa_ = 0;")

def destinos(t):
 t=once(t,'    previa = t;','    if(m.size()>2 && t>=previa && m[i-1]>=kGpuFsrPre && m[i-1]<=kGpuFsrOutput){\n      const auto ns=uint64_t(double(t-previa)*deko::kNsPorUnidadGpu)*ufc3::gpu::profiling::kPeriod;\n      fsr_gpu_ns_[m[i-1]-kGpuFsrPre]+=ns;\n      gpu_categorias_ns_[kGpuOtros]+=ns;\n    }\n    previa = t;')
 t=once(t,'    informe_sub_borrados_ = gpu_sub_borrados_ns_;','    informe_sub_borrados_ = gpu_sub_borrados_ns_;\n    informe_fsr_gpu_ns_=fsr_gpu_ns_;')
 t=once(t,'  const auto ms_borrado =', '  X360_INFORME("[fsr-gpu] sampled1/120 work: active={} input={}x{} output={}x{} mode={} pre={:.3f}ms EASU={:.3f}ms RCAS/output={:.3f}ms; elapsed GPU stages, not utilization; included in other bucket",\n    fsr_active_,fsr_input_w_,fsr_input_h_,fsr_output_w_,fsr_output_h_,fsr_mode_,\n    double(fsr_gpu_ns_[0]-informe_fsr_gpu_ns_[0])/1e6/fotogramas,\n    double(fsr_gpu_ns_[1]-informe_fsr_gpu_ns_[1])/1e6/fotogramas,\n    double(fsr_gpu_ns_[2]-informe_fsr_gpu_ns_[2])/1e6/fotogramas);\n  const auto ms_borrado =')
 # These categories are dimension heuristics, not semantic material identities.
 t=t.replace('reflejo {:.2f}', 'alvos-medios/540p {:.2f}').replace('"reflejo",','"medio/540p",')
 t=once(t,'  dkCmdBufDraw(cmd, DkPrimitive_Triangles, 3, 1, 0, 0);\n  ufc3::gpu::overlay::Draw', '  dkCmdBufDraw(cmd, DkPrimitive_Triangles, 3, 1, 0, 0);\n  MarcarGpu(kGpuOtros);\n  ufc3::gpu::overlay::Draw')
 return t
