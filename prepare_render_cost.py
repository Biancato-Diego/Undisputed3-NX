"""Reduce instrumentation and correct the title's540p pixel-space UI."""
from prepare_material_formats import once

def draws(t):
 t=once(t,'#include "material_capture.inc"','#include "material_capture.inc"\n#include "profile_sampling.inc"\n#include "ui_canvas.inc"')
 t=once(t,'  const uint64_t inicio_ns = deko::AhoraNs();','  const bool measured=ufc3::gpu::profiling::Detailed(trabajo_);\n  const uint64_t inicio_ns = measured?deko::AhoraNs():0;')
 t=once(t,'  auto cortar_etapa = [&](uint32_t etapa) {','  auto cortar_etapa = [&](uint32_t etapa) {\n    if(!measured)return;')
 t=once(t,'  uint64_t marca_sub = deko::AhoraNs();','  uint64_t marca_sub = measured?deko::AhoraNs():0;')
 t=once(t,'  auto cortar_sub = [&](uint32_t i) {','  auto cortar_sub = [&](uint32_t i) {\n    if(!measured)return;')
 t=once(t,'  std::memcpy(&compartidas[70], ndc, sizeof(ndc));','  ufc3::gpu::ui_canvas::Correct(p.vs->numero,r+kRegConstantesVs,viewport,ndc);\n  std::memcpy(&compartidas[70], ndc, sizeof(ndc));')
 t=once(t,'  const uint64_t record_ns=deko::AhoraNs()-inicio_ns-(nucleo_.NsEsperandoValla()-espera_inicio_ns);\n  ns_grabando_+=record_ns;',
 '''  const uint64_t record_ns=measured?deko::AhoraNs()-inicio_ns-(nucleo_.NsEsperandoValla()-espera_inicio_ns):0;
  ns_grabando_+=record_ns*ufc3::gpu::profiling::kPeriod;''')
 t=once(t,'  if(fotograma_%120==0)family_cost_.Add','  if(measured)family_cost_.Add')
 # Stage sums, like the aggregate CPU estimate, account for the sampling rate.
 t=once(t,'ns_etapas_[etapa] += (ahora - marca_etapa) - (espera - espera_etapa);','ns_etapas_[etapa] += ((ahora - marca_etapa) - (espera - espera_etapa))*ufc3::gpu::profiling::kPeriod;')
 t=once(t,'ns_sub_estado_[i] += ahora - marca_sub;','ns_sub_estado_[i] += (ahora - marca_sub)*ufc3::gpu::profiling::kPeriod;')
 return t

def destinos(t):
 t=once(t,'#include "resolve_cache.inc"','#include "resolve_cache.inc"\n#include "profile_sampling.inc"')
 t=once(t,'  std::vector<uint8_t>& m = marcas_[trabajo_ % kRanuras];\n  // The same category',
 '''  std::vector<uint8_t>& m = marcas_[trabajo_ % kRanuras];
  if(!ufc3::gpu::profiling::Emit(trabajo_,m.empty(),categoria==kGpuFin))return;
  // The same category''')
 t=once(t,'    if (t >= previa && m[i - 1] < kGpuCategorias) {','    if (m.size()>2 && t >= previa && m[i - 1] < kGpuCategorias) {')
 t=once(t,'gpu_categorias_ns_[m[i - 1]] += uint64_t(double(t - previa) * deko::kNsPorUnidadGpu);','gpu_categorias_ns_[m[i - 1]] += uint64_t(double(t - previa) * deko::kNsPorUnidadGpu)*ufc3::gpu::profiling::kPeriod;')
 t=once(t,'} else if (t >= previa && m[i - 1] >= kGpuSubBorradoPase','} else if (m.size()>2 && t >= previa && m[i - 1] >= kGpuSubBorradoPase')
 t=once(t,'const uint64_t ns = uint64_t(double(t - previa) * deko::kNsPorUnidadGpu);','const uint64_t ns = uint64_t(double(t - previa) * deko::kNsPorUnidadGpu)*ufc3::gpu::profiling::kPeriod;')
 t=once(t,'[deko3d] por fotograma: GPU sombras','[deko3d] estimated stage costs (1/120 sampled; total GPU uses every work): GPU sombras')
 t=once(t,'grabar un dibujo {:.2f} us en RenderDk (sin esperas a la GPU)','grabar un dibujo estimated {:.2f} us en RenderDk (1/120 sampled; sin esperas a la GPU)')
 return t

def gpu(t):
 t=once(t,'#include "shader_reload.inc"','#include "shader_reload.inc"\n#include "shader_identification.inc"')
 t=once(t,'  std::vector<uint32_t> ps_microcode_;','  ufc3::gpu::shader_identification::Cache<rex::x360::EntradaShader> identification_cache_;\n  uint64_t identification_cache_hits_=0;\n  std::vector<uint32_t> ps_microcode_;')
 t=once(t,'    const rex::x360::EntradaShader* entry = ufc3::shaders::Global().Identificar(type == 0, physical, microcode_);',
 '''    const uint64_t exact_hash=XXH3_64bits(microcode_.data(),microcode_.size()*sizeof(uint32_t));
    const auto* entry=identification_cache_.Find(type,exact_hash,microcode_);
    if(entry)++identification_cache_hits_;
    else{
      entry=ufc3::shaders::Global().Identificar(type==0,physical,microcode_);
      identification_cache_.Store(type,exact_hash,microcode_,entry);
    }''')
 t=once(t,'    REXLOG_INFO("[shader-reload] interval',
 '    REXLOG_INFO("[shader-identification] exact cache hits={} (bounded256; full word and stage comparison)",identification_cache_hits_);\n    identification_cache_hits_=0;\n    REXLOG_INFO("[shader-reload] interval')
 return t
