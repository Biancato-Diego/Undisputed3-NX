"""Context-bound backdrop correction and bounded original-draw GPU ranking."""
from prepare_material_formats import once

def header(t):
 return once(t,'  bool perfilando_ = false, perfil_pendiente_ = false;',
 '  uint32_t perfil_informes_=0;\n  bool perfilando_ = false, perfil_pendiente_ = false;')

def draws(t):
 t=once(t,'  ufc3::gpu::ui_canvas::Correct(p.vs->numero,r+kRegConstantesVs,viewport,ndc);',
 '''  ufc3::gpu::ui_canvas::Correct(p.vs->numero,r+kRegConstantesVs,viewport,ndc);
  ufc3::gpu::ui_canvas::CorrectBackground(p.vs->numero,ps?ps->numero:0,control_profundidad,claves[4]!=0,r+kRegConstantesVs,viewport,ndc);
  ufc3::gpu::ui_canvas::CorrectPortraitVideo(p.vs->numero,ps?ps->numero:0,control_profundidad,claves[4]!=0,r+kRegFetch,r+kRegConstantesVs,viewport,ndc);
  ufc3::gpu::ui_canvas::CorrectSubmissionSelectors(p.vs->numero,ps?ps->numero:0,control_profundidad,claves[4]!=0,r+kRegFetch,r+kRegConstantesVs,viewport,ndc);''')
 return once(t,'const bool repetir = marcar && repetible && dibujos_en_pase_ == 0 && perfil_marcas_.size() + 5 < kMarcasPerfil;',
 'const bool repetir = false; // diagnostic timestamps observe original draws only; never replay a draw')

def gpu(t):
 return once(t,'    REXCVAR_SET(nfsmw_dk_perfil_gpu_s, 0);',
 '''    bool detail=false;
    const std::filesystem::path flag="sdmc:/switch/ufc3/gpu_profile.flag";
    std::error_code profile_error;
    if(std::filesystem::exists(flag,profile_error)){
      detail=std::filesystem::remove(flag,profile_error)&&!profile_error;
      if(detail){
        if(FILE* f=std::fopen("sdmc:/switch/ufc3/gpu_fight_0150.txt","wb")){
          std::fputs("UFC3 GPU detail0.150; max3 original combat frames; serialized draw timestamps distort this frame; not a production FPS benchmark\\n",f);std::fclose(f);
        }
      }
    }
    REXCVAR_SET(nfsmw_dk_perfil_gpu_s,detail?20:0);
    REXLOG_INFO("[gpu-detail] enabled={} max3 frames; combat-like draws>=800;20s spacing; no replayed draws; gpu_fight_0150.txt",detail);''')

def destinos(t):
 t=once(t,'    InformeDelPerfil();\n    perfil_pendiente_ = false;',
 '''    InformeDelPerfil();
    ++perfil_informes_;
    perfil_pendiente_ = false;''')
 t=once(t,'  const uint64_t ahora = deko::AhoraNs();\n  if (ahora - perfil_ns_',
 '''  if(perfil_informes_>=3){REXCVAR_SET(nfsmw_dk_perfil_gpu_s,0);return;}
  if(dibujos_ultimo_fotograma_<800||ufc3::gpu::overlay::active_fps_target.load()!=60)return;
  const uint64_t ahora = deko::AhoraNs();
  if (ahora - perfil_ns_''')
 a=t.index('void RenderDk::InformeDelPerfil()');b=t.index('// ---- Statistics for the system',a)
 p=t[a:b]
 p=p.replace('void RenderDk::InformeDelPerfil() {', '''void RenderDk::InformeDelPerfil() {
  FILE* detail_file=std::fopen("sdmc:/switch/ufc3/gpu_fight_0150.txt","ab");
  auto detail_log=[&](auto format,auto&&...args){
    const auto line=fmt::format(fmt::runtime(format),std::forward<decltype(args)>(args)...);
    REXLOG_INFO("{}",line);
    if(detail_file){std::fwrite(line.data(),1,line.size(),detail_file);std::fputc('\\n',detail_file);}
  };''')
 p=p.replace('  REXLOG_INFO(', '  detail_log(').replace('    detail_log("{}",line);','    REXLOG_INFO("{}",line);')
 p=p.replace('orden_pases.size(), 12','orden_pases.size(), 20').replace('dibujos.size(), 8','dibujos.size(), 20')
 p=p.replace('shaders(por_ps, "PS", 15);','shaders(por_ps, "PS", 20);').replace('shaders(por_vs, "VS", 6);','shaders(por_vs, "VS", 20);\n  if(detail_file)std::fclose(detail_file);')
 t=t[:a]+p+t[b:]
 return t
