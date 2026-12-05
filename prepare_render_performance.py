"""Correct format-alias cache churn and the disabled per-draw profiler."""
from prepare_material_formats import once
def patch(text):
    text=once(text,'#include <rex/cvar.h>','#include <rex/cvar.h>\n#include "resolve_cache.inc"')
    # Only the two alternate-resolve lookup keys change; dimension matching still
    # uses the actual stored image size, including the existing fallback policy.
    old='ClaveOtra(base, r.imagen.ancho, r.imagen.alto, era_profundidad)'
    new='''ufc3::gpu::resolve::Key(base,r.imagen.ancho,r.imagen.alto,
      ufc3::gpu::resolve::Kind(r.imagen.formato,DkImageFormat_RGBA8_Unorm,DkImageFormat_R8_Unorm,
        DkImageFormat_RG16_Unorm,DkImageFormat_RGBA16_Float,DkImageFormat_Z24S8),era_profundidad)'''
    text=once(text,old,new)
    old='ClaveOutra(base, ancho, alto, profundidad)'.replace('Outra','Otra')
    new='''ufc3::gpu::resolve::Key(base,ancho,alto,
          ufc3::gpu::resolve::Kind(formato_host,DkImageFormat_RGBA8_Unorm,DkImageFormat_R8_Unorm,
            DkImageFormat_RG16_Unorm,DkImageFormat_RGBA16_Float,DkImageFormat_Z24S8),profundidad)'''
    text=once(text,old,new)
    text=once(text,'''void RenderDk::PerfilAlCambiarDeFotograma() {
  if (!perfil_bloque_) {
    return;
  }''','''void RenderDk::PerfilAlCambiarDeFotograma() {
  // A buffer may have been allocated before Activate sets the interval to0.
  // Zero means disabled, rather than a profile of every frame.
  if (!perfil_bloque_ || REXCVAR_GET(nfsmw_dk_perfil_gpu_s) <= 0) {
    perfilando_ = false;
    return;
  }''')
    return text

def patch_draws(text):
    text=once(text,'        return Rechazar(65, "packed 10/11/11 vertices outside source buffer");',
              '''      {
        static uint32_t diagnostics=0;
        if(diagnostics++<8) REXLOG_WARN("[geometry-range] VS={} packed slot={} format={} stride={} offset={} vmin={} vmax={} base={:08X} bytes={} end={} words={:08X},{:08X}",
          p.vs->numero,fetch.slot,fetch.format,fetch.stride,fetch.offset,vmin,vmax,base,bytes,end,f0,f1);
        return Rechazar(65, "packed 10/11/11 vertices outside source buffer");
      }''')
    return once(text,'      Avisar(11, "vertices mas alla del final de su bufer: se recorta");',
              '''      static uint32_t diagnostics=0;
      if(diagnostics++<8) REXLOG_WARN("[geometry-range] VS={} slot={} stride={} vmin={} vmax={} address={:08X} available={} begin={} needed={} words={:08X},{:08X}",
        p.vs->numero,enlace.ranura,enlace.zancada,vmin,vmax,direccion,disponibles,inicio,necesarios,d0,d1);
      Avisar(11, "vertices mas alla del final de su bufer: se recorta");''')
