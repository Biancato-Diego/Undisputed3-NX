"""Memoize fixed-function decoding only; retain identical emitted GPU commands."""
from prepare_material_formats import once

def header(s):
 s=once(s,'#include "cpu_draw_cache.inc"','#include "cpu_draw_cache.inc"\n#include "fixed_state_cache.inc"')
 return once(s,'  ufc3::gpu::RecentMetadata<EntradaShader,InfoShader> info_hot_;',
  '  ufc3::gpu::RecentMetadata<EntradaShader,InfoShader> info_hot_;\n  ufc3::gpu::fixed_state::Cache fixed_state_cache_;')

def draws(s):
 start=s.index('  // --- Fixed state, each block only when it changes')
 end=s.index('  {\n    const float mezcla_constante[4]',start)
 block=s[start:end]
 old='  bool repetible = true;'
 assert block.count(old)==1
 block=block.replace(old,'  repetible = true;')
 pre='''  // Exact decoded-state reuse. Target presence changes blending/depth layout;
  // dynamic blend constants, depth bias, primitive restart and framing remain
  // checked below on every draw. g_.valido invalidates this across other passes.
  const ufc3::gpu::fixed_state::Key fixed_key={modo_sc,uint32_t(con_sesgo),uint32_t(sin_recorte),uint32_t(solo_exportar),mascaras,
    uint32_t(bool(claves[0]))|(uint32_t(bool(claves[1]))<<1)|(uint32_t(bool(claves[2]))<<2)|(uint32_t(bool(claves[3]))<<3)|(uint32_t(bool(claves[4]))<<4),
    r[kMezcla[0]],r[kMezcla[1]],r[kMezcla[2]],r[kMezcla[3]],control_profundidad,
    r[gr::XE_GPU_REG_RB_STENCILREFMASK],r[gr::XE_GPU_REG_RB_STENCILREFMASK_BF]};
  bool repetible;
  if (fixed_state_cache_.Reuse(g_.valido,fixed_key)) {
    repetible=fixed_state_cache_.replayable;
  } else {
'''
 post='''    fixed_state_cache_.Remember(fixed_key,repetible);
  }
'''
 return s[:start]+pre+block+post+s[end:]

def destinos(s):
 return once(s,'  X360_INFORME("[cpu-bindings]',
  '  X360_INFORME("[cpu-fixed-state] exact-reuses={} decoded={} interval; GPU commands/materials unchanged",fixed_state_cache_.hits,fixed_state_cache_.misses);\n'
  '  fixed_state_cache_.hits=fixed_state_cache_.misses=0;\n  X360_INFORME("[cpu-bindings]')
