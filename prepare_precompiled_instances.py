"""Load verified native vertex programs directly; don't JIT them on Switch."""
from prepare_material_formats import once
def patch(text):
 text=once(text,'#include "instanced_fetch.inc"','#include "instanced_fetch.inc"\n#include "precompiled_instances.inc"\n#include "precompiled_variants.inc"')
 text=once(text,'const uint32_t variante = entrada.vertices ? (de_texto ? kTodasLasSalidas : salidas) : variante_ps;',
   'const uint32_t variante = entrada.vertices ? (de_texto ? kTodasLasSalidas : ufc3::gpu::instance::Enabled(entrada.numero) ? (espec==0 ? ufc3::gpu::precompiled::SelectOutputs(info.huella,salidas) : kTodasLasSalidas) : salidas) : variante_ps;')
 anchor='  if (const std::vector<uint8_t>* dksh = cache_.Buscar(clave_cache)) {'
 return once(text,anchor,'''  if(entrada.vertices && espec==0) {
    const auto native=ufc3::gpu::precompiled::GetVariant(info.huella,variante);
    if(!native.empty()) {
      std::vector<uint8_t> program(native.begin(),native.end());
      REXLOG_INFO("[deko3d] precompiled instance VS n{} loaded without runtime compilation ({} bytes)",entrada.numero,program.size());
      return cargar(program);
    }
  }
'''+anchor)
