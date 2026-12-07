"""Independent AA/FSR and fused RCAS output, preserving gamma-before-EASU."""
from prepare_material_formats import once

def header(t):
 t=once(t,'std::array<std::unique_ptr<DkShader>, 16> rampas_','std::array<std::unique_ptr<DkShader>, 32> rampas_')
 return once(t,'std::array<bool, 16> rampas_intentadas_','std::array<bool, 32> rampas_intentadas_')

def destinos(t):
 t=once(t,'#include "fsr_shaders.inc"','#include "fsr_shaders.inc"\n#include "fsr_rcas_source.inc"')
 t=once(t,'  variante &= 15;','  variante &= 31;')
 t=once(t,'  glsl += kFsRampaTail;', '''  glsl += (variante & 16) ? "#define RCAS_FINAL 1\\n" : "#define RCAS_FINAL 0\\n";
  if(variante & 16) glsl += ufc3::gpu::fsr::kFsrRcasSource;
  glsl += kFsRampaTail;'''.replace('ufc3::gpu::fsr::kFsrRcasSource','kFsrRcasSource'))
 t=once(t,'#if FXAA\n  texel = Fxaa(','''#if RCAS_FINAL
  uvec4 con; FsrRcasCon(con,0.5);
  FsrRcasF(texel.r,texel.g,texel.b,uvec2(pixel),con);
  texel=clamp(texel,0.0,1.0);
#elif FXAA
  texel = Fxaa(''')
 old='  const bool fsr_aa_required=ufc3::gpu::overlay::fsr.load()&&ancho<ancho_salida&&alto<alto_salida&&!ufc3::gpu::overlay::edge_aa.load();\n  const bool fxaa = (ufc3::gpu::overlay::edge_aa.load() || ufc3::gpu::overlay::fxaa.load()) && (ufc3::gpu::overlay::fxaa.load() || hooks_.Fxaa() || fsr_aa_required);'
 t=once(t,old,'  const bool fxaa = ufc3::gpu::overlay::fxaa.load() || (ufc3::gpu::overlay::edge_aa.load() && hooks_.Fxaa());')
 return t
