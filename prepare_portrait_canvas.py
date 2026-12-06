"""Fit only the observed low-resolution split fighter-preview camera."""
from prepare_material_formats import once
def draws(text):
 text=once(text,'#include "ui_canvas.inc"','#include "ui_canvas.inc"\n#include "portrait_canvas.inc"')
 anchor='  ufc3::gpu::ui_canvas::Correct(p.vs->numero,r+kRegConstantesVs,viewport,ndc);'
 return once(text,anchor,'''  if(ufc3::gpu::portrait::Fit(p.vs->numero,claves[4]!=0,r+kRegConstantesVs,viewport,ndc)){
    static bool reported=false;
    if(!reported){reported=true;REXLOG_INFO("[portrait-canvas] fitted 540p split preview; combat/UI camera unchanged");}
  }
'''+anchor)
