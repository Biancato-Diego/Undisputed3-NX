from prepare_material_formats import once
def draws(t):
 t=once(t,'#include "material_capture.inc"','#include "material_capture.inc"\n#include "npc_inputs.inc"\n#include "npc_auto_capture.inc"\n#include <rex/filesystem.h>\n#include <filesystem>')
 anchor='  cortar_etapa(0);'
 return once(t,anchor,'''  unsigned auto_npc_id=0;
  if(!volcando_captura_ && ps && ps->numero==238 && ufc3::gpu::npc_auto::Enabled()){
    static ufc3::gpu::npc_auto::Gate npc_gate;
    auto_npc_id=npc_gate.Admit(ps->numero,p.vs->numero,r+kRegFetch);
  }
  const unsigned npc_capture_id=volcando_captura_?unsigned(volcando_captura_):auto_npc_id;
  if(npc_capture_id && ps && ps->numero==238){
    const auto folder=rex::filesystem::GetExecutableFolder()/"capturas-0.136";
    std::array<ufc3::gpu::npc_capture::VertexHead,16> heads{};
    for(size_t b=0;b<entrada->enlaces.size();++b){
      const auto& packed=packed_sources[b];const auto& source=origenes[b];const auto& binding=entrada->enlaces[b];
      heads[b]={source.datos,packed.data?packed.Bytes():source.bytes,binding.ranura,uint32_t(source.orden),binding.zancada};
    }
    if(auto_npc_id){std::error_code error;std::filesystem::create_directories(folder,error);}
    if(ufc3::gpu::npc_capture::Dump(npc_capture_id,ps->numero,p.vs->numero,r+kRegFetch,p.vs_microcodigo,std::span(heads.data(),entrada->enlaces.size()),memoria_->TranslatePhysical(0),folder.string())){
      if(auto_npc_id){
        const auto prefix=folder.string()+"/npc_c"+std::to_string(npc_capture_id);
        ufc3::gpu::npc_capture::Write(prefix+"_vs_constants.bin",r+kRegConstantesVs,4096);
        ufc3::gpu::npc_capture::Write(prefix+"_ps_constants.bin",r+kRegConstantesPs,4096);
        ufc3::gpu::npc_capture::Write(prefix+"_fetch.bin",r+kRegFetch,192*4);
        ufc3::gpu::npc_capture::Write(prefix+"_bool_loop.bin",r+kRegBooleanos,40*4);
      }
      REXLOG_INFO("[npc-inputs] exact BC3 textures, vertex buffer heads and patched VS saved for capture{} automatic={}",npc_capture_id,bool(auto_npc_id));
    }
  }
'''+anchor)
