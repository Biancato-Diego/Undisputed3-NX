from prepare_material_formats import once

def presenter(t):
 t=once(t,'#include <switch.h>','#include <switch.h>\n#include "overlay_state.inc"\n#include "display_interval.inc"')
 t=once(t,'    cadena_.Crear(proveedor_.dispositivo(), ancho, alto, 0, ventana);','    cadena_.Crear(proveedor_.dispositivo(), ancho, alto, 0, ventana);\n    display_interval_.Reset();')
 t=once(t,'    const int imagen = cadena_.Adquirir();','''    display_interval_.Update(ufc3::gpu::overlay::vsync.load(),[&](int interval){
      const Result rc=nwindowSetSwapInterval(ventana_,uint32_t(interval));
      if(R_FAILED(rc)){REXLOG_WARN("[display-vsync] apply failed interval={} result={:08X}",interval,rc);return false;}
      REXLOG_INFO("[display-vsync] applied interval={} (three swapchain images; guest vblank unchanged)",interval);
      return true;
    });
    const int imagen = cadena_.Adquirir();''')
 return once(t,'  Presentacion cadena_;','  Presentacion cadena_;\n  ufc3::gpu::DisplayInterval display_interval_;')

def destinos(t):
 t=once(t,'  } else if (presentador) {','  } else if (presentador && !ufc3::gpu::overlay::SkipOutput(fotograma_)) {')
 return once(t,'const bool fxaa = ufc3::gpu::overlay::fxaa.load() || hooks_.Fxaa() || fsr_aa_required;',
  'const bool fxaa = (ufc3::gpu::overlay::edge_aa.load() || ufc3::gpu::overlay::fxaa.load()) && (ufc3::gpu::overlay::fxaa.load() || hooks_.Fxaa() || fsr_aa_required);')
