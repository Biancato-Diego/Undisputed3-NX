from prepare_material_formats import once

def patch_gpu(t):
 t=once(t,'#define UFC3_DEKO3D 1','#define UFC3_DEKO3D 1\n#include "shader_state.inc"')
 start=t.index('    // The same vertex shader loaded again from the same address')
 end=t.index('    vs_physical_ = physical;',start)
 t=t[:start]+'    // A fetch may change at any instruction, even with identical first/middle/last words.\n    const size_t n = microcode_.size();\n    if (physical && entry && entry == vs_ && physical == vs_physical_ && n &&\n        ufc3::gpu::shader_state::Equal(microcode_,vs_microcode_)) return;\n'+t[end:]
 return t

def patch_library(t):
 t='#include "shader_state.inc"\n'+t
 t=once(t,'uint32_t palabras, primera, media, ultima;','std::vector<uint32_t> codigo;')
 a=t.index('      if (v.palabras == n');b=t.index('        ++d.estadisticas.por_direccion;',a)
 t=t[:a]+'      if (v.entrada->vertices==vertices && ufc3::gpu::shader_state::Equal(v.codigo,microcodigo)) {\n'+t[b:]
 t=once(t,'if (distintas <= std::max<size_t>(3, microcodigo.size() / 8)) {','if (distintas == 0) {')
 a=t.index('        d.validadas[fisica & 0x1FFFFFFF] =');b=t.index('        return it->second;',a)
 t=t[:a]+'        d.validadas[fisica & 0x1FFFFFFF] = {it->second, std::vector<uint32_t>(microcodigo.begin(),microcodigo.end())};\n'+t[b:]
 return t
