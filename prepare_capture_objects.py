"""Manual object geometry, effective clipping and an image before the UI."""
from prepare_material_formats import once
import re
def header(t):
 return once(t,'  bool CrearShadersSalida();','''  unsigned object_capture_=0,object_draw_=0;
  const ImagenDk* object_scene_=nullptr;
  bool object_scene_saved_=false;
  bool CrearShadersSalida();''')
def draws(t):
 t=once(t,'#include "material_capture.inc"','#include "material_capture.inc"\n#include "capture_mesh.inc"')
 anchor='  const bool measured=ufc3::gpu::profiling::Detailed(trabajo_);'
 t=once(t,anchor,'''  if(volcando_captura_){
    if(object_capture_!=unsigned(volcando_captura_)){
      object_capture_=unsigned(volcando_captura_);object_draw_=0;object_scene_=nullptr;object_scene_saved_=false;
      ufc3::gpu::capture::meshes.Begin((rex::filesystem::GetExecutableFolder()/ufc3::gpu::capture::SessionFolder()).string(),object_capture_);
    }
    const unsigned vs=p.vs->numero;
    if(object_scene_ && !object_scene_saved_ && (vs==443||vs==490||vs==534)){
      TerminarPase();VolcarPaso(*object_scene_,0xFFFFFFFEu,true);OlvidarEstado();object_scene_saved_=true;
      volcado_dibujos_.push_back("  stage PRE_UI: image base FFFFFFFE; models before the interface");
    }
  }
'''+anchor)
 anchor='      if (ps) {\n        for (const SamplerShader& sampler : ps->samplers) {'
 t=once(t,anchor,'''      const unsigned object_id=++object_draw_;
      linea+=fmt::format(" draw={} clip={},{},{}x{} raw_scissor={:08X},{:08X} window={:08X} surface={:08X} ndc={:.6g},{:.6g},{:.6g},{:.6g}",
        object_id,tijera.x,tijera.y,tijera.width,tijera.height,r[gr::XE_GPU_REG_PA_SC_WINDOW_SCISSOR_TL],
        r[gr::XE_GPU_REG_PA_SC_WINDOW_SCISSOR_BR],r[gr::XE_GPU_REG_PA_SC_WINDOW_OFFSET],r[gr::XE_GPU_REG_RB_SURFACE_INFO],ndc[0],ndc[1],ndc[2],ndc[3]);
      if((control_profundidad&2u) && !destino_sombras && p.vs->numero!=443 && p.vs->numero!=490 && p.vs->numero!=534 && viewport[2]>=900 && std::abs(viewport[3])>=500){
        const auto directory=rex::filesystem::GetExecutableFolder()/ufc3::gpu::capture::SessionFolder();
        std::vector<uint32_t> meta={object_id,uint32_t(p.vs->numero),ps?uint32_t(ps->numero):~0u,uint32_t(primitiva),elementos,vmin,vmax,
          uint32_t(con_indices),uint32_t(indices32),uint32_t(indices_orden),uint32_t(reinicio),indice_reinicio,uint32_t(desplazamiento),uint32_t(entrada->enlaces.size()),entrada->n_atributos};
        std::vector<ufc3::gpu::capture::Chunk> chunks={
          {1,r+kRegConstantesVs,4096},{2,r+kRegConstantesPs,4096},{3,r+kRegFetch,192*4},{4,r+kRegBooleanos,40*4},
          {5,p.vs_microcodigo.data(),uint32_t(p.vs_microcodigo.size_bytes())},{6,r+0x2000,0x400*4},
          {7,entrada->atributos.data(),uint32_t(entrada->n_atributos*sizeof(entrada->atributos[0]))},
          {9,viewport,sizeof(viewport)},{10,ndc,sizeof(ndc)},{11,&tijera,sizeof(tijera)}};
        if(con_indices)chunks.push_back({8,indices_datos,n_indices*(indices32?4u:2u)});
        for(size_t b=0;b<entrada->enlaces.size();++b){
          const auto& pack=packed_sources[b];const auto& raw=origenes[b];const auto& binding=entrada->enlaces[b];
          const uint8_t* data=pack.data?pack.data:raw.datos;
          const uint32_t bytes=pack.data?pack.Bytes():raw.bytes;
          meta.insert(meta.end(),{binding.ranura,binding.zancada,pack.data?pack.endian:uint32_t(raw.orden),uint32_t(bool(pack.data)),
            pack.sign,pack.integer,pack.count,uint32_t(uintptr_t(data)-uintptr_t(memoria_->TranslatePhysical(0)))});
          chunks.push_back({uint32_t(0x100+b),data,bytes});
        }
        uint64_t offset=0;
        if(ufc3::gpu::capture::meshes.Save(directory.string(),unsigned(volcando_captura_),meta,chunks,offset))
          linea+=fmt::format(" object_archive=objetos_c{}.bin offset={}",volcando_captura_,offset);
        else linea+=" object_archive=OMITTED_OR_FAILED";
      }
'''+anchor)
 t=once(t,'  ++dibujados_;\n  cortar_etapa(5);','''  if(volcando_captura_ && (con_indices?n_indices:cuenta)>6 && p.vs->numero!=443 && p.vs->numero!=490 && p.vs->numero!=534 &&
     (control_profundidad&2u) && !destino_sombras && !ms_activo_ &&
     viewport[2]>=900 && std::abs(viewport[3])>=500 && imagenes_pase_[0])object_scene_=imagenes_pase_[0];
  ++dibujados_;
  cortar_etapa(5);''')
 return t
def destinos(t):
 t=once(t,'#include "render_capture.inc"','#include "render_capture.inc"\n#include "capture_mesh.inc"')
 t=re.sub(r'"capturas-\d+\.\d+"','ufc3::gpu::capture::SessionFolder()',t)
 t=once(t,'ufc3::gpu::capture::Poll()', 'ufc3::gpu::capture::Poll(!volcando_captura_ && pasos_.empty())')
 t=once(t,'queued single frame {}/4; intermediate pixels in capturas','queued single frame {}; manual captures have no four-frame limit')
 t=once(t,'fmt::format("paso_c{}_{:02}_{:08X}_{}x{}.ppm", p.captura, p.numero, p.base, p.ancho, p.alto)',
 '''(p.base==0xFFFFFFFEu ? fmt::format("antes_interface_c{}.ppm",p.captura) :
          fmt::format("paso_c{}_{:02}_{:08X}_{}x{}.ppm", p.captura, p.numero, p.base, p.ancho, p.alto))''')
 t=once(t,'    const auto trace_path=','''    if(!ufc3::gpu::capture::meshes.Finish())ufc3::gpu::capture::Failed(unsigned(volcando_captura_));
    volcado_dibujos_.push_back(fmt::format("  objects saved={} omitted={} bytes={} failed={}",ufc3::gpu::capture::meshes.records,
      ufc3::gpu::capture::meshes.omitted,ufc3::gpu::capture::meshes.bytes,ufc3::gpu::capture::meshes.failed));
    const auto trace_path=''')
 t=once(t,'      else REXLOG_ERROR("[render-capture] draw trace write failed {}",trace_path.string());',
 '''      else {ufc3::gpu::capture::Failed(unsigned(volcando_captura_));REXLOG_ERROR("[render-capture] draw trace write failed {}",trace_path.string());}''')
 t=once(t,'    } else REXLOG_ERROR("[render-capture] draw trace open failed {} errno={}",trace_path.string(),errno);',
 '''    } else {ufc3::gpu::capture::Failed(unsigned(volcando_captura_));REXLOG_ERROR("[render-capture] draw trace open failed {} errno={}",trace_path.string(),errno);}''')
 t=once(t,'    else REXLOG_ERROR("[render-capture] file failed {} errno={}",ruta.string(),file_error);',
 '''    else {ufc3::gpu::capture::Failed(unsigned(p.captura));REXLOG_ERROR("[render-capture] file failed {} errno={}",ruta.string(),file_error);}''')
 t=once(t,'    DestruirImagen(p.imagen);\n    pasos_.erase',
 '''    if(pasos_.size()==1 && !volcando_captura_ && ufc3::gpu::capture::failed_capture.load()!=unsigned(p.captura))ufc3::gpu::capture::Saved(unsigned(p.captura));
    DestruirImagen(p.imagen);
    pasos_.erase''')
 return t
