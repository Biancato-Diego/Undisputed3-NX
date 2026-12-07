"""Preserve the complete split-preview resolve instead of shrinking the actors."""
from prepare_material_formats import once

def header(t):
 return once(t,'  unsigned object_capture_=0,object_draw_=0;',
 '''  uint64_t preview_clear_frame_=~uint64_t(0);
  std::array<ImagenDk*,5> preview_clear_targets_{};
  unsigned object_capture_=0,object_draw_=0;''')
def draws(t):
 t=once(t,'#include "ui_canvas.inc"','#include "ui_canvas.inc"\n#include "preview_clip.inc"')
 anchor='  compartidas[64] = (r[kRegBooleanos] & 0xFFFF)'
 return once(t,anchor,'''  {
    uint32_t clip_rect[4]={tijera.x,tijera.y,tijera.width,tijera.height};
    if(ufc3::gpu::preview_clip::Extend(p.vs->numero,claves[4]!=0&&(control_profundidad&2u),g_.pase_ancho,g_.pase_alto,
       r+kRegConstantesVs,viewport,ndc,clip_rect)){
      tijera={clip_rect[0],clip_rect[1],clip_rect[2],clip_rect[3]};
      // Physical EDRAM ownership remains limited to the original 540 rows.
      // The extra virtual rows still need the SAME clear preparation as the
      // original useful area, before the first actor draw can test depth.
      const uint32_t preview_rows=(tijera.y+tijera.height)*(ms_activo_?2u:1u);
      // The title's draw-based clear covers only 544 physical rows and does
      // not update the deferred-clear bookkeeping. Force the virtual tail
      // once per frame/target set, never between two actors or material passes.
      bool preview_clear=preview_clear_frame_!=fotograma_;
      for(unsigned target=0;target<5;++target)
        preview_clear|=preview_clear_targets_[target]!=imagenes_pase_[target];
      if(preview_clear){
        const uint32_t from=540u*(ms_activo_?2u:1u);
        for(uint32_t color=0,binding=0;color<4;++color)
          if(ImagenDk* image=imagenes_pase_[color])BorrarFilas(*image,binding++,from,std::min(preview_rows,image->alto));
        if(imagenes_pase_[4])BorrarFilas(*imagenes_pase_[4],0,from,std::min(preview_rows,imagenes_pase_[4]->alto));
        preview_clear_frame_=fotograma_;preview_clear_targets_=imagenes_pase_;g_.valido=false;
      }
      for(uint32_t color=0,binding=0;color<4;++color)
        if(ImagenDk* image=imagenes_pase_[color])CompletarBanda(*image,preview_rows,true,binding++);
      if(imagenes_pase_[4])CompletarBanda(*imagenes_pase_[4],preview_rows,true,0);
      static bool reported=false;
      if(!reported){reported=true;REXLOG_INFO("[preview-clip] preserved 720-row split-preview resolve; window-space positions unchanged");}
    }
  }
'''+anchor)
