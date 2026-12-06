"""Use the physical vertex texture fetch slot selected by Xenos microcode."""
from prepare_material_formats import once
def draws(text):
 text=once(text,'#include "ui_canvas.inc"','#include "ui_canvas.inc"\n#include "vertex_texture_fetch.inc"')
 text=once(text,'static std::unordered_map<uint64_t,uint32_t> vertex_texture_masks;',
  'static std::unordered_map<uint64_t,uint32_t> vertex_texture_masks;\nstatic std::unordered_map<uint64_t,std::array<uint8_t,32>> vertex_texture_fetches;')
 old='if(entrada.vertices)vertex_texture_masks[info.huella]=g.texturas;'
 new='if(entrada.vertices){vertex_texture_masks[info.huella]=g.texturas;vertex_texture_fetches[info.huella]=ufc3::gpu::vertex_texture::Slots(entrada.microcodigo);}'
 assert text.count(old)==2;text=text.replace(old,new)
 old='''    const uint32_t* fetch=r+kRegFetch+slot*6;
    uint32_t width=0,height=0;bool point=false;uint64_t valid_until=0;'''
 new='''    const uint32_t fetch_slot=vertex_texture_fetches.at(InfoDe(*p.vs).huella)[slot];
    const uint32_t* fetch=r+kRegFetch+fetch_slot*6;
    uint32_t width=0,height=0;bool point=false;uint64_t valid_until=0;'''
 return once(text,old,new)
