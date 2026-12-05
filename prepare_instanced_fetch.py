"""Shaders201/508 update r0.x before fetching; attribute indices are wrong."""
from prepare_material_formats import once
def patch(t):
 t=once(t,'#include "manual_vfetch.inc"','#include "manual_vfetch.inc"\n#include "instanced_fetch.inc"')
 t=once(t,'    const uint32_t ordinal = ordinal_manual++;',
        '    const uint32_t ordinal = ordinal_manual++;\n    if(ufc3::gpu::instance::Enabled(vs.numero))continue; // fetch the shader-computed index in its storage buffer')
 t=once(t,'  uint32_t descriptores_manuales[32][4]{};',
        '  uint32_t descriptores_manuales[32][4]{};\n  ufc3::gpu::instance::Packet instance_packet;')
 anchor='    const InfoShader& info = InfoDe(*e);\n    bool shader_manual = false;'
 block='''    const InfoShader& info = InfoDe(*e);
    if(e->vertices && ufc3::gpu::instance::Enabled(e->numero)) {
      if(info.buffers!=1 || !(info.ubos&8) || e->elementos.size()!=ufc3::gpu::instance::Count(e->numero))
        return Rechazar(66,"instance shader library and renderer ABI disagree");
      for(uint32_t ordinal=0;ordinal<e->elementos.size();++ordinal) {
        ufc3::gpu::manual::Fetch fetch{};
        if(!ufc3::gpu::manual::Resolve(e->microcodigo,p.vs_microcodigo,e->elementos,ordinal,fetch))
          return Rechazar(67,"instance fetch declaration not found");
        const uint32_t f0=r[kRegFetch+fetch.slot*2],f1=r[kRegFetch+fetch.slot*2+1];
        const uint32_t address=f0&0x1FFFFFFC,size=((f1>>2)&0xFFFFFF)*4;
        const bool valid=(f0&3)==uint32_t(xenos::FetchConstantType::kVertex)&&uint64_t(address)+size<=kMemoriaFisica;
        if(valid && size && export_bloque_)SincronizarExportaciones(address,address+size);
        int stream=instance_packet.Add({valid?address:0u,valid?size:0u,f1&3},
          [&](uint32_t a){return memoria_->TranslatePhysical(a);});
        if(stream<0)return Rechazar(68,"instance packet exceeds bounded upload");
        descriptores_manuales[ordinal][0]=uint32_t(stream)|(fetch.format<<8)|(fetch.sign<<16)|(fetch.integer<<17);
        descriptores_manuales[ordinal][1]=uint32_t(fetch.offset);
        descriptores_manuales[ordinal][2]=fetch.stride;
        descriptores_manuales[ordinal][3]=CodigoRemapeo(fetch.original_swizzle,fetch.swizzle);
      }
      const uint32_t bytes=uint32_t(instance_packet.bytes.size());
      buferes_vf[n_buferes_vf++]={DkStage_Vertex,0,instance_packet.bytes.data(),xenos::Endian::kNone,bytes,0};
      bytes_buferes_vf+=((bytes+255)&~255u)+DK_UNIFORM_BUF_ALIGNMENT;
      bloque_manual=true;
      continue;
    }
    bool shader_manual = false;'''
 t=once(t,anchor,block)
 # The packet is transient: an address-only geometry cache cannot identify it.
 t=once(t,'    if (v.bytes && geometria_.activo()) {','    if (v.bytes && v.datos!=instance_packet.bytes.data() && geometria_.activo()) {')
 return t
