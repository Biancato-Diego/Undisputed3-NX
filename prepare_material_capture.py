from prepare_material_formats import once
def draws(t):
 t=once(t,'#include "render_capture.inc"','#include "render_capture.inc"\n#include "material_capture.inc"')
 anchor='    if (volcando_captura_) {\n      std::string linea = fmt::format('
 add='''    if(volcando_captura_ && ps){
      static ufc3::gpu::capture::MaterialBudget material_budget;
      static ufc3::gpu::capture::MaterialBudget actor_budget;
      // Some captured actor draws occur after draw1148. Reserve a separate
      // bounded bank so early shadow/world passes cannot consume their space.
      const uint32_t v=p.vs->numero, f=ps->numero;
      const bool actor=v==99||v==295||v==438||v==303||v==525||
        f==55||f==109||f==126||f==168||f==238||f==266||f==334;
      auto& budget=actor?actor_budget:material_budget;
      uint64_t key=(uint64_t(p.vs->numero)<<32)|ps->numero;
      // The same shader may draw fighters and the ring-card character with
      // different textures/tints. Deduplicate material inputs, not shader IDs.
      for(unsigned word=0;word<256*4;++word)key=(key^r[kRegConstantesPs+word])*1099511628211ull;
      for(unsigned word=0;word<16*6;++word)key=(key^r[kRegFetch+word])*1099511628211ull;
      for(unsigned word=0;word<40;++word)key=(key^r[kRegBooleanos+word])*1099511628211ull;
      if(budget.Admit(volcando_captura_,key)){
        std::string material=fmt::format("  m PS n{} VS n{} format=raw-u32 color={:08X} depth={:08X} constants=",ps->numero,p.vs->numero,r[gr::XE_GPU_REG_RB_COLORCONTROL],r[gr::XE_GPU_REG_RB_DEPTHCONTROL]);
        material.reserve(22000);
        for(unsigned word=0;word<256*4;++word)ufc3::gpu::capture::HexWord(material,r[kRegConstantesPs+word]);
        material+=" vs-constants=";
        for(unsigned word=0;word<256*4;++word)ufc3::gpu::capture::HexWord(material,r[kRegConstantesVs+word]);
        material+=" bool-loop=";
        for(unsigned word=0;word<40;++word)ufc3::gpu::capture::HexWord(material,r[kRegBooleanos+word]);
        material+=" all-fetch=";
        for(unsigned word=0;word<32*6;++word)ufc3::gpu::capture::HexWord(material,r[kRegFetch+word]);
        for(const SamplerShader& sampler:ps->samplers)if(sampler.registro<16){
          material+=fmt::format(" t{}=",sampler.registro);
          const auto* fetch=r+kRegFetch+uint32_t(sampler.registro)*6;
          for(unsigned word=0;word<6;++word)ufc3::gpu::capture::HexWord(material,fetch[word]);
        }
        if(budget.Commit(uint32_t(material.size())))volcado_dibujos_.push_back(std::move(material));
      }
    }
'''
 return once(t,anchor,add+anchor)
