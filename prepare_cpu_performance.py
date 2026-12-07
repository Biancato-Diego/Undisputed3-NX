from prepare_material_formats import once
def destinos(t):
 t=once(t,'#include "resolve_cache.inc"','#include "resolve_cache.inc"\n#include "tile_owner_fast.inc"')
 anchor='  // A run: consecutive tiles of one tile row that come from consecutive tiles of one row of the same other target.'
 t=once(t,anchor,'''  ++ufc3::gpu::tiles::checks;
  if(!ufc3::gpu::tiles::Foreign(dueno_baldosa_.data(),imagen.clave_edram,imagen.edram_base,uint64_t(por_fila)*filas_baldosas)){
    ++ufc3::gpu::tiles::fast_returns;return;
  }
'''+anchor)
 t=once(t,"""  for (uint32_t k = y0 / 16; k < hasta; ++k) {
    for (uint32_t j = 0; j < por_fila; ++j) {
      dueno_baldosa_[(imagen.edram_base + k * por_fila + j) % kBaldosas] = imagen.clave_edram;
    }
  }""","""  const uint32_t from=y0/16;
  if(hasta>from)ufc3::gpu::tiles::Stamp(dueno_baldosa_.data(),imagen.clave_edram,
      imagen.edram_base+from*por_fila,uint64_t(hasta-from)*por_fila);""")
 t=once(t,'  tomar();\n}\n\n// ---- The GPU profile by draw',"""  X360_INFORME("[cpu-performance] tile checks={} fast returns={} render target copies preserved; workers=existing cache=existing",
    ufc3::gpu::tiles::checks,ufc3::gpu::tiles::fast_returns);
  tomar();
}

// ---- The GPU profile by draw""")
 if 'fsr_aa_required' not in t:
  t=once(t,'  const bool fxaa = hooks_.Fxaa();','  const bool fxaa = ufc3::gpu::overlay::fxaa.load() || hooks_.Fxaa();')
 t=once(t,'  X360_INFORME("[cpu-performance] tile checks=', '  X360_INFORME("[cpu-upload] packet checks={} hits={} bytes not uploaded={} (exact bytes, same work only)",packet_upload_cache_.lookups,packet_upload_cache_.hits,packet_upload_cache_.saved_bytes);\n  X360_INFORME("[cpu-performance] tile checks=')
 return t

def draws(t):
 t=once(t,'#include "instanced_fetch.inc"','#include "instanced_fetch.inc"\n#include "instance_packet_plan.inc"')
 t=once(t,'  ufc3::gpu::instance::Packet instance_packet;','  ufc3::gpu::instance::PlannedPacket instance_packet;')
 t=once(t,"""        int stream=instance_packet.Add({valid?address:0u,valid?size:0u,f1&3},
          [&](uint32_t a){return memoria_->TranslatePhysical(a);});""","""        int stream=instance_packet.Plan({valid?address:0u,valid?size:0u,f1&3});""")
 t=once(t,'      const uint32_t bytes=uint32_t(instance_packet.bytes.size());',"""      instance_packet.Build([&](uint32_t base){return memoria_->TranslatePhysical(base);});
      ++ufc3::gpu::instance::packets_built;
      ufc3::gpu::instance::packet_streams+=instance_packet.count;
      ufc3::gpu::instance::packet_bytes+=instance_packet.bytes.size();
      if((ufc3::gpu::instance::packets_built&4095u)==0)REXLOG_INFO("[cpu-packet] single-allocation built={} streams={} bytes={}",
        ufc3::gpu::instance::packets_built,ufc3::gpu::instance::packet_streams,ufc3::gpu::instance::packet_bytes);
      const uint32_t bytes=uint32_t(instance_packet.bytes.size());""")
 t=once(t,'    const uint32_t tam = (std::max(v.bytes, 16u) + 15) & ~15u;',"""    const uint32_t tam = (std::max(v.bytes, 16u) + 15) & ~15u;
    const bool packet_upload=v.bytes&&v.bytes<=256u*1024u&&v.datos==instance_packet.bytes.data();
    const uint64_t packet_hash=packet_upload?XXH3_64bits(v.datos,v.bytes):0;
    if(packet_upload){
      const uint64_t cached=packet_upload_cache_.Find(trabajo_,packet_hash,v.datos,v.bytes);
      if(cached){dkCmdBufBindStorageBuffer(cmd,v.etapa,v.enlace,cached-v.inicio,tam+v.inicio);continue;}
    }""")
 t=once(t,'    std::memset(s.cpu + v.bytes, 0, tam - v.bytes);  // only the padding: the ring is CPU-uncached',"""    std::memset(s.cpu + v.bytes, 0, tam - v.bytes);  // only the padding: the ring is CPU-uncached
    if(packet_upload)packet_upload_cache_.Store(trabajo_,packet_hash,v.datos,v.bytes,s.gpu);""")
 return t
