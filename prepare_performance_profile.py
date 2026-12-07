from prepare_material_formats import once

def patch_draws(t):
 t=once(t,'#include "render_capture.inc"','#include "render_capture.inc"\n#include "performance_profile.inc"')
 anchor='  const uint64_t inicio_ns = deko::AhoraNs();'
 t=once(t,anchor,'  if(p.ps && ufc3::gpu::performance::SkipAudience(p.vs->numero,p.ps->numero)) {\n    static bool reported=false;\n    if(!reported){reported=true;REXLOG_INFO("[performance] instanced 3D audience disabled (VS201 + PS182/428)");}\n    return true;\n  }\n'+anchor)
 return t

def patch_gpu(t):
 for name in ['nfsmw_nativo_saltar_invisibles','nfsmw_nativo_z_temprana','nfsmw_nativo_sin_ps_sin_color']:
  t=once(t,'REXCVAR_SET('+name+', false);','REXCVAR_SET('+name+', true);')
 t=once(t,'    REXCVAR_SET(deko_volcar_pasos, 0);','    REXCVAR_SET(deko_volcar_pasos, 0);\n    REXLOG_INFO("[performance] profile=performance audience=instanced-off early-depth=on no-color-PS=off exact-shader-state=on");')
 return t
