"""Keep resolve clears within their source rectangle (cube atlases and tiles)."""
from prepare_material_formats import once

def partial_body(image, depth):
    bind = ('dkCmdBufBindRenderTargets(clear_cmd,nullptr,0,&clear_view);' if depth else
            'dkCmdBufBindRenderTarget(clear_cmd,&clear_view,nullptr);')
    clear = ('dkCmdBufClearDepthStencil(clear_cmd,true,target.borrado_z,0xFF,target.borrado_estencil);' if depth else
             'dkCmdBufClearColorFloat(clear_cmd,0,DkColorMask_RGBA,target.borrado_color[0],target.borrado_color[1],target.borrado_color[2],target.borrado_color[3]);')
    return f'''      // UFC3 partial resolve clear: preserve the other atlas faces / tiles.
      auto& target=*{image};
      AntesDeCambiarDestino(&target);
      EscribirMuestras(target);
      AsegurarTrabajo();
      TerminarPase();
      AntesDe3D();
      MarcarGpu(kGpuSubPendiente);
      const DkImageView clear_view=VistaCompleta(target.imagen);
      DkCmdBuf clear_cmd=nucleo_.comandos();
      {bind}
      const DkScissor clear_scissor={{clear_rect.x,clear_rect.y,clear_rect.width,clear_rect.height}};
      dkCmdBufSetScissors(clear_cmd,0,&clear_scissor,1);
      {clear}
      target.borrado_pendiente=false;
      target.contenido_invalido=false;
      borrado_previo_.erase(target.serie); // a rectangular clear doesn't cover the whole image
      OlvidarEstado();
'''

def patch(text):
    text=once(text,'#include <rex/cvar.h>','#include <rex/cvar.h>\n#include "resolve_clear.inc"')
    anchor='  // nfsmw_nativo_saltar_borrados_repetidos: the target already holds that value and nothing has been drawn since.'
    text=once(text,anchor,'''  const auto clear_rect=ufc3::gpu::clear::Region(x0,y0,x1,y1,muestras,destino_render->ancho,destino_render->alto);
  const bool partial_clear=!clear_rect.Covers(destino_render->ancho,AltoDeBorrado(*destino_render));
'''+anchor)
    text=once(text,'  if (borrar_color && saltar_repetidos) {','  if (borrar_color && saltar_repetidos && !partial_clear) {')
    anchor='  if (borrar_color) {\n    const uint64_t valor ='
    text=once(text,anchor,'''  if (borrar_color && !clear_rect.Empty()) {
    if(partial_clear) HacerBorradoPendiente(*destino_render); // finish the previous clear using its own value
    const uint64_t valor =''')
    start=text.index('    // Done when the target is next bound (EmpezarPase), resolved or painted, not now:')
    end=text.index('\n  if ((control >> 9) & 0x1)',start)
    old=text[start:end]
    assert old.endswith('  }')
    text=text[:start]+'''    if(partial_clear) {
'''+partial_body('destino_render',False)+'''      ++borrados_;
    } else {
'''+old[:-3]+'''    }
  }
'''+text[end:]
    anchor='  SombraMinimoAntesDeBorrar(*profundidad);'
    text=once(text,anchor,'''  int32_t x0,y0,x1,y1;
  if(!Rectangulo(reg,pitch,x0,y0,x1,y1))return;
  const auto clear_rect=ufc3::gpu::clear::Region(x0,y0,x1,y1,muestras,profundidad->ancho,profundidad->alto);
  if(clear_rect.Empty())return;
  const bool partial_clear=!clear_rect.Covers(profundidad->ancho,AltoDeBorrado(*profundidad));
  if(partial_clear)HacerBorradoPendiente(*profundidad);
'''+anchor)
    text=once(text,'  if (saltar_repetidos && previo.dibujos == dibujados_ && previo.valor == reg.rb_depth_clear) {',
                   '  if (!partial_clear && saltar_repetidos && previo.dibujos == dibujados_ && previo.valor == reg.rb_depth_clear) {')
    text=once(text,'  profundidad->borrado_pendiente = true;\n  static const bool aplazar =',
             '''  if(partial_clear) {
'''+partial_body('profundidad',True)+'''    return;
  }
  profundidad->borrado_pendiente = true;
  static const bool aplazar =''')
    return text
