"""Exact recent texture bindings, coalesced constants and normal float scales."""
from prepare_material_formats import once

def header(t):
 t=once(t,'#include "readback_pool.inc"','#include "readback_pool.inc"\n#include "cpu_draw_cache.inc"')
 return once(t,'  } texturas_previas_;','  };\n  ufc3::gpu::cpu_draw::Recent<TexturasPrevias,8> texture_bindings_;')

def draws(t):
 t=once(t,'#include "npc_inputs.inc"','#include "npc_inputs.inc"\n#include "cpu_draw_cache.inc"')
 a=t.index('  auto iguales = [&](',t.index('uint32_t EmpujarDiferencias('))
 b=t.index('\n}\n',a)
 t=t[:a]+'''  return ufc3::gpu::cpu_draw::PushRuns(actual,sombra,desde,hasta,
    [&](uint32_t offset,uint32_t bytes,const uint32_t* data){
      dkCmdBufPushConstants(cmd,bloque,tam_bloque,offset,bytes,data);++empujes;
    });'''+t[b:]
 t=once(t,'    texturas_previas_.ps=nullptr;','    texture_bindings_.Clear();')
 a=t.index('  if (ps && texturas_previas_.ps == ps')
 b=t.index('    if (iguales) {',a)
 match=t[a:b].replace('  if (ps && texturas_previas_.ps == ps','  const auto* cached_bindings=ps?texture_bindings_.Find([&](const TexturasPrevias& candidate){\n    if (!(candidate.ps == ps')
 match=match.replace('texturas_previas_.','candidate.')
 match=match.replace('candidate.dir_coches == dir_coches) {','candidate.dir_coches == dir_coches))return false;')
 match+='    return iguales;\n  }):nullptr;\n'
 out_end=t.index('  uint64_t valido_minimo',b)
 hit=t[b:out_end].replace('    if (iguales) {','  if(cached_bindings){').replace('texturas_previas_.','cached_bindings->')
 assert hit.endswith('    }\n  }\n')
 hit=hit[:-len('    }\n  }\n')]+'  }\n'
 t=t[:a]+match+hit+t[out_end:]
 t=once(t,'    texturas_previas_.ps = ps;','    auto& texturas_previas_=texture_bindings_.Insert();\n    texturas_previas_.ps = ps;')
 t=once(t,'    const float factor = std::ldexp(1.0f, int32_t(r[kInfoColorSesgo[i]] << 6) >> 26);\n    std::memcpy(&compartidas[124 + i], &factor, sizeof(factor));',
 '    compartidas[124+i]=ufc3::gpu::cpu_draw::ColorScaleBits(r[kInfoColorSesgo[i]]);')
 return t


def destinos(t):
 return once(t,'  X360_INFORME("[cpu-packed]',
  '  X360_INFORME("[cpu-bindings] recent texture cache hits={} entries=8; exact fetch/work/generation/expiry checks",texture_bindings_.hits);\n  texture_bindings_.hits=0;\n  X360_INFORME("[cpu-packed]')
