"""Defer packed conversion until upload; reuse fully validated converted buffers."""
from prepare_material_formats import once
def header(t):
 t=once(t,'#include "frame_batch.inc"','#include "frame_batch.inc"\n#include "packed_vertices.inc"')
 return once(t,'  uint64_t batch_plans_=', '  uint64_t packed_hits_=0,packed_conversions_=0,packed_vertices_=0,packed_ns_=0;\n  uint64_t batch_plans_=')
def draws(t):
 t=once(t,'  std::array<std::vector<uint8_t>, 16> vertices_expandidos;',
            '  std::array<ufc3::gpu::packed::Source,16> packed_sources{};')
 t=once(t,'ufc3::gpu::manual::Resolve(p.vs->microcodigo, p.vs_microcodigo,\n                                    p.vs->elementos, enlace.ranura - 128, fetch)',
            'resolve_manual(p.vs,enlace.ranura-128,fetch)')
 start=t.index('      auto& converted = vertices_expandidos[b];')
 end=t.index('      continue;',start)
 t=t[:start]+'''      const auto* source=memoria_->TranslatePhysical(base)+begin;
      packed_sources[b]={source,fetch.stride,f1&3,fetch.sign,fetch.integer,vertices};
      origenes[b]={source,static_cast<xenos::Endian>(0),vertices*16};
      bytes_vertices+=vertices*16;
'''+t[end:]
 t=t.replace('vertices_expandidos[b].empty()','!packed_sources[b].data')
 anchor='    const Origen& origen = origenes[b];'
 t=once(t,anchor,anchor+'''
    if(const auto& source=packed_sources[b];source.data){
      const uint64_t began=deko::AhoraNs();
      bool converted=false;
      auto convert=[&](uint8_t* destination,uint32_t&,uint32_t&){
        converted=true;
        ufc3::gpu::packed::Convert(source,destination);
        ++packed_conversions_;packed_vertices_+=source.count;
      };
      deko::AlmacenGeometria::Resultado stored{};
      if(geometria_.activo())stored=geometria_.Buscar(source.data,source.Bytes(),source.Mode(),origen.bytes,convert);
      if(stored.gpu){
        geometria_.Usar(stored.entrada,trabajo_);
        bufers[b]={stored.gpu,origen.bytes};if(!converted)++packed_hits_;
      }else{
        const deko::Subida upload=nucleo_.Reservar(origen.bytes,16);
        if(!upload)return Rechazar(13,"no upload space for packed vertices");
        uint32_t unused_min=0,unused_max=0;convert(upload.cpu,unused_min,unused_max);
        bufers[b]={upload.gpu,origen.bytes};
      }
      packed_ns_+=deko::AhoraNs()-began;
      continue;
    }
''')
 return t
def destinos(t):
 anchor='  X360_INFORME("[cpu-batch]'
 return once(t,anchor,'''  X360_INFORME("[cpu-packed] reused={} conversions={} vertices={} CPU-us={}; full source hashes, no temporary vertex allocations",packed_hits_,packed_conversions_,packed_vertices_,packed_ns_/1000);
  packed_hits_=packed_conversions_=packed_vertices_=packed_ns_=0;
'''+anchor)
