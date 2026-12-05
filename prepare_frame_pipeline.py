from prepare_material_formats import once

def header(t):
 t=once(t,'#include "packet_upload_cache.inc"','#include "packet_upload_cache.inc"\n#include "frame_pipeline.inc"')
 return once(t,'  ufc3::gpu::packet_cache::Cache packet_upload_cache_;','  ufc3::gpu::packet_cache::Cache packet_upload_cache_;\n  ufc3::gpu::FramePipeline frame_pipeline_;')

def draws(t):
 t=once(t,'#include <rex/cvar.h>','#include <rex/cvar.h>\nREXCVAR_DECLARE(int32_t, deko_volcar_pasos);')
 # Remove the 0.100 experiment: <1% of uploaded bytes reused on hardware,
 # while its hashing/snapshot overhead increased the measured buffer stage.
 a=t.index('    const bool packet_upload=');b=t.index('    // Kept from an earlier frame',a)
 t=t[:a]+t[b:]
 t=once(t,'    if(packet_upload)packet_upload_cache_.Store(trabajo_,packet_hash,v.datos,v.bytes,s.gpu);\n','')
 # The 0.102 device run still spent ~24ms/frame idle with five works/frame.
 # Restore the proven whole-frame submission order; no new uploads are reused.
 return t

def destinos(t):
 return once(t,'  X360_INFORME("[cpu-upload] packet checks=', '''  X360_INFORME("[frame-pipeline] disabled:0.102 device measurements showed no reduction in idle time; original complete-frame submission restored");
  X360_INFORME("[cpu-upload] packet checks=''')
