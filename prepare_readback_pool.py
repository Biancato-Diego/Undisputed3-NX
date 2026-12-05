from prepare_material_formats import once
def header(t):
 t=once(t,'#include "frame_batch.inc"','#include "frame_batch.inc"\n#include "readback_pool.inc"')
 return once(t,'  std::vector<LecturaAplazada> lecturas_aplazadas_;','  std::vector<LecturaAplazada> lecturas_aplazadas_;\n  ufc3::gpu::readback::Pool<ImagenDk> readback_pool_;')
def destinos(t):
 t=once(t,'      DestruirImagen(l.imagen);  // its memory is given back after this work\'s fence',
 '''      if(!readback_pool_.Return(uint32_t(trabajo_%kRanuras),l.imagen))
        DestruirImagen(l.imagen);  // deferred free if the bounded pool is full''')
 anchor='''  if (CrearImagen(aplazada.imagen, DkImageType_2D, imagen.formato, ancho, alto, 1, 1,
                  DkImageFlags_UsageRender | DkImageFlags_Usage2DEngine, "lectura de vuelta") &&'''
 t=once(t,anchor,'''  const uint32_t pool_slot=uint32_t(trabajo_%kRanuras);
  const bool safe_pool=nucleo_.TrabajoAbierto()&&lecturas_[pool_slot].trabajo==trabajo_;
  if ((readback_pool_.Take(pool_slot,ancho,alto,uint32_t(imagen.formato),safe_pool,aplazada.imagen) ||
       CrearImagen(aplazada.imagen, DkImageType_2D, imagen.formato, ancho, alto, 1, 1,
                  DkImageFlags_UsageRender | DkImageFlags_Usage2DEngine, "lectura de vuelta")) &&''')
 t=once(t,'  geometria_.Destruir();\n  nucleo_.Destruir();','''  for(auto& slot:readback_pool_.slots)for(auto& image:slot)DestruirImagen(image);
  geometria_.Destruir();
  nucleo_.Destruir();''')
 t=once(t,'  const auto ms = [&](uint32_t c)',
 '''  X360_INFORME("[readback-pool] exact-size staging reuses={} returned={} retained-KiB={}; original slot fences and guest copies retained",
    readback_pool_.hits,readback_pool_.kept,(readback_pool_.bytes[0]+readback_pool_.bytes[1]+readback_pool_.bytes[2])/1024);
  const auto ms = [&](uint32_t c)''')
 return t
