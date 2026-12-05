"""Remove proven passing uniform kills without changing depth/stencil state."""
from prepare_material_formats import once

def header(t):
 return once(t,'  uint32_t perfil_informes_=0;',
 '  uint64_t uniform_alpha_draws_=0,uniform_alpha_last_=0,uniform_alpha_pending_=0,uniform_alpha_pending_last_=0;\n  uint32_t perfil_informes_=0;')

def draws(t):
 t=once(t,'#include "ui_canvas.inc"','#include "ui_canvas.inc"\n#include "uniform_alpha.inc"')
 t=once(t,'  // nfsmw_nativo_sin_desenfoque:', '''  // The canonical alpha operand of these exact library shaders is uniform.
  // An everywhere-passing test can be dropped: the resulting shader has no
  // discard, so native early depth/stencil remains legal even for Z writers.
  uint32_t especializacion_ps=especializacion;
  if(ps && (especializacion&2u) &&
     ufc3::gpu::uniform_alpha::Elide(ps->numero,InfoDe(*ps).huella,ps->kills,ps->salidas,
       r+kRegConstantesPs,funcion_alfa,umbral_alfa)){
    especializacion_ps &= ~(2u|(7u<<kSpecFuncionAlfaDesplazamiento));
  }
  // nfsmw_nativo_sin_desenfoque:''')
 t=once(t,'  const DkShader* fs = ps ? ShaderDe(*ps, especializacion, 0, variante_ps) : (fs_vacio_valido_ ? &fs_vacio_ : nullptr);', '''  const DkShader* fs=nullptr;
  // Keep drawing the original material while the existing patched compiler
  // builds this optional specialization. Never substitute stock-uam binaries.
  if(ps && especializacion_ps!=especializacion && variante_ps==0 && !REXCVAR_GET(deko_diagnostico_magenta)){
    const auto& info=InfoDe(*ps);
    const uint32_t opaque=especializacion_ps&info.mascara;
    const ClaveCargado loaded{ps,opaque,0};
    const deko::CacheDksh::Clave cache_key{info.huella,opaque,0};
    if(cargados_.find(loaded)!=cargados_.end() || cache_.Buscar(cache_key)){
      fs=ShaderDe(*ps,especializacion_ps,0,0);
      if(fs)++uniform_alpha_draws_;
    }else{
      ++uniform_alpha_pending_;
      const uint64_t key=XXH3_64bits(&cache_key,sizeof(cache_key));
      if(en_fondo_.emplace(key,true).second){
        const auto code=deko::SpirvAGlsl(ps->spirv,opaque);
        if(!code.glsl.empty()){
          std::weak_ptr<Bandeja> mailbox=bandeja_;
          compilador_.Encolar(false,code.glsl,[mailbox,cache_key](deko::Compilador::Resultado result){
            if(const auto box=mailbox.lock()){
              std::lock_guard<std::mutex> lock(box->candado);
              if(result.ok)box->hechas.emplace_back(cache_key,std::move(result.dksh));
              else ++box->fallidas;
            }
          });
        }
      }
    }
  }
  if(!fs)fs=ps?ShaderDe(*ps,especializacion,0,variante_ps):(fs_vacio_valido_?&fs_vacio_:nullptr);''')
 return t

def destinos(t):
 return once(t,'  const uint64_t dibujos = dibujados_ - informe_dibujos_;', '''  const uint64_t dibujos = dibujados_ - informe_dibujos_;
  REXLOG_INFO("[uniform-alpha] passing material tests removed={} interval draws; original-fallback={} while optional variant compiles; depth/stencil unchanged",uniform_alpha_draws_-uniform_alpha_last_,uniform_alpha_pending_-uniform_alpha_pending_last_);
  uniform_alpha_last_=uniform_alpha_draws_;uniform_alpha_pending_last_=uniform_alpha_pending_;''')
