#pragma once
#include <deko3d.h>
#include <cstring>
#include "overlay_geometry.inc"
#include "overlay_shaders.inc"
namespace ufc3::gpu::overlay {
template<class Core> void Draw(Core& core,DkCmdBuf cmd){
 const bool menu_visible=visible.load(std::memory_order_acquire),fps_visible=show_fps.load();
 const bool capture_visible=ufc3::gpu::capture::Notice();
 if(!menu_visible&&!fps_visible&&!capture_visible)return;
 static DkShader vertex{},fragment{};static bool loaded=false,attempted=false;
 if(!attempted){attempted=true;loaded=core.CargarShader(vertex,vert,"config menu vertex")&&core.CargarShader(fragment,frag,"config menu fragment");}
 if(!loaded)return;
 const auto& fps=FpsGeometry();
 static const std::vector<Vertex> empty;
 std::vector<Vertex> menu;
 const auto* geometry=fps_visible?&fps:&empty;
 if(menu_visible){
  menu=Geometry();if(fps_visible)menu.insert(menu.end(),fps.begin(),fps.end());geometry=&menu;
 }
 if(capture_visible){
  auto notice=CaptureGeometry();
  if(!menu_visible)menu.assign(geometry->begin(),geometry->end());
  menu.insert(menu.end(),notice.begin(),notice.end());geometry=&menu;
 }
 const uint32_t bytes=uint32_t(geometry->size()*sizeof(Vertex));
 const auto upload=core.Reservar(bytes,DK_UNIFORM_BUF_ALIGNMENT);
 if(!upload)return;
 std::memcpy(upload.cpu,geometry->data(),bytes);
 core.InvalidarCodigoSiHaceFalta();
 const DkShader* shaders[]={&vertex,&fragment};
 dkCmdBufBindShaders(cmd,DkStageFlag_GraphicsMask,shaders,2);
 dkCmdBufBindStorageBuffer(cmd,DkStage_Vertex,0,upload.gpu,bytes);
 dkCmdBufDraw(cmd,DkPrimitive_Triangles,uint32_t(geometry->size()),1,0,0);
}
}
