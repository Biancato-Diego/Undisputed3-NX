from prepare_material_formats import once
def patch(t):
 t=once(t,'#include "performance_profile.inc"','#include "performance_profile.inc"\n#include "texture_quality.inc"')
 t=once(t,'REXCVAR_DECLARE(bool, deko_msaa_real);','REXCVAR_DECLARE(bool, deko_msaa_real);\nREXCVAR_DECLARE(bool, nfsmw_nativo_mipmaps);')
 anchor='  const uint32_t dir_coches = ps ? DireccionSombraCoches() : 0;'
 t=once(t,anchor,'''  // Only depth-tested3D materials are eligible. UI, vertex textures, depth,
  // render targets and non-mipmapped images retain their original sampling.
  static const bool resident_mips=REXCVAR_GET(nfsmw_nativo_mipmaps);
  const uint32_t texture_quality=resident_mips&&(control_profundidad&2u)?uint32_t(ufc3::gpu::overlay::texture_quality.load()):0u;
  if(texture_quality_previous_!=texture_quality){
    texturas_previas_.ps=nullptr;
    texture_quality_previous_=texture_quality;
  }
'''+anchor)
 t=once(t,'      const DkResHandle h = dkMakeTextureHandle(cache.ranura, cache.sampler);','''      uint32_t selected_sampler=cache.sampler,quality_fetch[6];
      if((sampler.tipo==7||sampler.tipo==12)&&ufc3::gpu::texture_quality::Select(fetch,texture_quality,quality_fetch))
        selected_sampler=SamplerDe(quality_fetch,false);
      const DkResHandle h = dkMakeTextureHandle(cache.ranura, selected_sampler);''')
 t=once(t,'        tex0_sampler = cache.sampler;','        tex0_sampler = selected_sampler;')
 return t
