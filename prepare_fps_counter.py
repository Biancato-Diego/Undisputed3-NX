from prepare_material_formats import once
def destinos(t):
    t=once(t,'#include "overlay_draw.inc"','#include "overlay_draw.inc"\n#include "fps_counter.inc"')
    a=t.index('bool RenderDk::Presentar(')
    b=t.index('\n}',a)+2
    return t[:a]+once(t[a:b],'  const uint64_t ahora = deko::AhoraNs();','  const uint64_t ahora = deko::AhoraNs();\n  ufc3::gpu::fps::counter.Record(ahora);')+t[b:]
