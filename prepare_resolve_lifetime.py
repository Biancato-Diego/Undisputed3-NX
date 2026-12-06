"""Bound guest-mirrored RGBA4 resolve retention without discarding GPU-only data."""
from prepare_material_formats import once
def header(t):
 t=once(t,'  struct Resuelta {','  struct Resuelta {\n    ufc3::gpu::resolve::Lifetime lifetime;')
 t=once(t,'  void SoltarTexturasSiHaceFalta();','  void SoltarTexturasSiHaceFalta();\n  void SoltarResueltasReflejadas();')
 return '#include "resolve_lifetime.inc"\n'+t
def destinos(t):
 # Creation and both reuse paths count as use; texture lookups below also count.
 t=once(t,'      r.formato_guest = formato;\n      r.imagen.intercambio_rb = intercambio_rb;\n      return &r;',
 '''      r.formato_guest = formato;
      r.imagen.intercambio_rb = intercambio_rb;
      r.lifetime.used_frame=fotograma_;
      return &r;''')
 t=once(t,'      return &de_vuelta;','      de_vuelta.lifetime.used_frame=fotograma_;\n      return &de_vuelta;')
 t=once(t,'  r.formato_guest = formato;\n  r.imagen.intercambio_rb',
        '  r.lifetime.used_frame=fotograma_;\n  r.formato_guest = formato;\n  r.imagen.intercambio_rb')
 t=once(t,'  return &it->second.imagen;\n}\n\nconst ImagenDk* RenderDk::TexturaResuelta',
        '  it->second.lifetime.used_frame=fotograma_;\n  return &it->second.imagen;\n}\n\nconst ImagenDk* RenderDk::TexturaResuelta')
 t=once(t,'      ++bandas_resueltas_;','      r.lifetime.used_frame=fotograma_;\n      ++bandas_resueltas_;')
 t=once(t,'  for (const auto& [clave, r] : resueltas_otras_) {','  for (auto& [clave, r] : resueltas_otras_) {')
 t=once(t,'      considerar(r.imagen);','      r.lifetime.used_frame=fotograma_;\n      considerar(r.imagen);')
 # This point is reached only after a readback has actually been queued. Version
 # gaps keep an image ineligible. The GC runs AFTER completed readbacks are applied.
 t=once(t,'  if (lecturas_hechas_++ == 0) {','''  if(((reg.rb_copy_dest_info>>7)&63)==15) {
    for(auto& [base,r]:resueltas_) if(&r.imagen==&imagen) {
      r.lifetime.Readback(imagen.version,trabajo_);break;
    }
  }
  if (lecturas_hechas_++ == 0) {''')
 t=once(t,'  SoltarTexturasSiHaceFalta();','  SoltarTexturasSiHaceFalta();\n  SoltarResueltasReflejadas();')
 anchor='// ---- Real 4x MSAA (rex/x360/deko/render.h)'
 code='''void RenderDk::SoltarResueltasReflejadas() {
  uint64_t bytes=0;
  for(const auto& [base,r]:resueltas_) if(r.formato_guest==15)bytes+=r.imagen.memoria.bytes;
  for(const auto& [key,r]:resueltas_otras_) if(r.formato_guest==15)bytes+=r.imagen.memoria.bytes;
  if(bytes<=(192ull<<20))return;
  uint64_t retired=0,saved=0;
  auto collect=[&](auto& cache) {
    for(auto it=cache.begin();it!=cache.end() && bytes>(128ull<<20);) {
      auto& r=it->second;
      const uint32_t base=uint32_t(it->first);
      bool pinned=frontal_.pendiente && frontal_.resuelta==&r;
      for(const auto& [key,target]:destinos_)
        pinned=pinned||(target.contenido_invalido && target.resuelta_base==base);
      const bool done=r.lifetime.mirrored_work && nucleo_.TrabajoTerminado(r.lifetime.mirrored_work);
      if(r.lifetime.Retirable(r.formato_guest,r.imagen.version,fotograma_,done,pinned)) {
        const auto size=r.imagen.memoria.bytes;
        DestruirImagen(r.imagen); // existing slot-fence deferred free; no GPU wait
        it=cache.erase(it);bytes-=size;saved+=size;++retired;
      } else ++it;
    }
  };
  collect(resueltas_otras_);collect(resueltas_);
  if(retired) {
    ++generacion_texturas_;texture_bindings_.Clear();
    // A CPU texture with the same address may predate the resolved image.
    // Force its next real lookup to hash the current guest bytes in full.
    for(auto& [key,t]:texturas_) {
      t.fotograma=UINT64_MAX;t.siguiente=0;t.intervalo=1;t.muestra_valida=false;
    }
    REXLOG_INFO("[resolve-lifetime] retired={} GPU-MB={} retained-packed-MB={}; every write guest-mirrored, completed, unused120frames",retired,saved>>20,bytes>>20);
  }
}

'''
 return once(t,anchor,code+anchor)
