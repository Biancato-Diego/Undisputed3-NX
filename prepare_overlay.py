from prepare_material_formats import once

def patch_destinos(t):
 t=once(t,'#include "resolve_cache.inc"','#include "resolve_cache.inc"\n#include "overlay_draw.inc"')
 a=t.index('bool RenderDk::PintarSalida');b=t.index('bool RenderDk::Presentar',a)
 section=t[a:b];section=once(section,'  OlvidarEstado();','  ufc3::gpu::overlay::Draw(nucleo_,cmd);\n  OlvidarEstado();')
 section=once(section,'  dkCmdBufBindTexture(cmd, DkStage_Fragment, 0, dkMakeTextureHandle(ranura, 0));',
    '  const uint32_t nearest_fetch[6]={uint32_t((2<<10)|(2<<13)|(2<<16)),0,0,0,0,0};\n  const uint32_t output_sampler=ufc3::gpu::overlay::bilinear.load()?0:SamplerDe(nearest_fetch,false);\n  dkCmdBufBindTexture(cmd, DkStage_Fragment, 0, dkMakeTextureHandle(ranura, output_sampler));')
 t=t[:a]+section+t[b:]
 t=once(t,'  static const int32_t en_vuelo = REXCVAR_GET(deko_fotogramas_en_vuelo);','  const int32_t en_vuelo = ufc3::gpu::overlay::queued_frames.load();')
 return t

def patch_draws(t):
 anchor='  const uint64_t inicio_ns = deko::AhoraNs();'
 return once(t,anchor,'  if(ufc3::gpu::overlay::SkipEdges(p.vs->numero))return true;\n'+anchor)
