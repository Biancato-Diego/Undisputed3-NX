"""Reject stale resolves when physical memory now contains another texture format."""
from prepare_material_formats import once
def header(t):
 return once(t,'const ImagenDk* TexturaResuelta(uint32_t direccion, uint32_t ancho, uint32_t alto);',
               'const ImagenDk* TexturaResuelta(uint32_t direccion, uint32_t ancho, uint32_t alto, uint32_t formato);')
def textures(t):
 return once(t,'TexturaResuelta(base & 0x1FFFFFFF, (f[2] & 0x1FFF) + 1, ((f[2] >> 13) & 0x1FFF) + 1)',
               'TexturaResuelta(base & 0x1FFFFFFF, (f[2] & 0x1FFF) + 1, ((f[2] >> 13) & 0x1FFF) + 1, f[1]&63)')
def destinos(t):
 t=once(t,'#include "resolve_cache.inc"','#include "resolve_cache.inc"\n#include "resolve_fetch.inc"')
 t=once(t,'const ImagenDk* RenderDk::TexturaResuelta(uint32_t direccion, uint32_t ancho, uint32_t alto) {',
 '''const ImagenDk* RenderDk::TexturaResuelta(uint32_t direccion, uint32_t ancho, uint32_t alto, uint32_t formato) {
  if(!ufc3::gpu::resolve::Family(formato))return nullptr;''')
 t=once(t,'  const ImagenDk* actual = TexturaResuelta(direccion);',
 '''  const ImagenDk* actual = TexturaResuelta(direccion);
  const auto current=resueltas_.find(direccion);
  if(current!=resueltas_.end() && !ufc3::gpu::resolve::Compatible(formato,current->second.formato_guest))actual=nullptr;''')
 return once(t,'if (uint32_t(clave) == direccion && r.escrita && r.imagen.formato != DkImageFormat_Z24S8)',
               'if (uint32_t(clave) == direccion && r.escrita && r.imagen.formato != DkImageFormat_Z24S8 && ufc3::gpu::resolve::Compatible(formato,r.formato_guest))')
