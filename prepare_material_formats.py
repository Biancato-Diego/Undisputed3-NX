"""Packed resolve/texture conversion plus bounded skin-material observations."""
def once(t,a,b):
    assert t.count(a)==1,(a[:100],t.count(a))
    return t.replace(a,b)
def destinos(t):
    t=once(t,'#include <rex/cvar.h>','#include <rex/cvar.h>\n#include "render_capture.inc"\n#include "capture_file.inc"')
    t=once(t,'  if (!capturas || origen.profundidad || pasos_usados_ >= kPasosMaximo) {',
           '''  if (!capturas && !volcando_captura_) {
    return;
  }
  if (origen.profundidad || pasos_usados_ >= kPasosMaximo) {''')
    t=once(t,'    if (!bloque_pasos_) return;',
           '    if (!bloque_pasos_) { REXLOG_ERROR("[render-capture] GPU readback allocation failed"); return; }')
    t=once(t,'                   DkImageFlags_UsageRender | DkImageFlags_Usage2DEngine, "paso volcado")) {\n    return;',
           '                   DkImageFlags_UsageRender | DkImageFlags_Usage2DEngine, "paso volcado")) {\n    REXLOG_ERROR("[render-capture] intermediate image allocation failed");\n    return;')
    start=t.index('    if (FILE* f = std::fopen(ruta.string().c_str(), "wb")) {',t.index('void RenderDk::EscribirPasos()'))
    end=t.index('    DestruirImagen(p.imagen);',start)
    t=t[:start]+'''    int file_error=0;
    if(ufc3::gpu::capture::WritePpm(ruta.string().c_str(),rgba,kPasoAncho,kPasoAlto,file_error))
      REXLOG_INFO("[render-capture] saved and reopened {}",ruta.string());
    else REXLOG_ERROR("[render-capture] file failed {} errno={}",ruta.string(),file_error);
'''+t[end:]
    t=once(t,'    volcado_dibujos_.clear();\n    volcando_captura_ = 0;',
           '''    const auto trace_path=rex::filesystem::GetExecutableFolder()/"capturas"/
      fmt::format("draws_c{}.txt",volcando_captura_);
    if(FILE* trace=std::fopen(trace_path.string().c_str(),"wb")) {
      bool okay=true;
      for(const std::string& line:volcado_dibujos_)
        if(std::fprintf(trace,"%s\\n",line.c_str())<0)okay=false;
      if(std::fclose(trace)!=0)okay=false;
      if(okay) REXLOG_INFO("[render-capture] draw trace written {}",trace_path.string());
      else REXLOG_ERROR("[render-capture] draw trace write failed {}",trace_path.string());
    } else REXLOG_ERROR("[render-capture] draw trace open failed {} errno={}",trace_path.string(),errno);
    REXLOG_INFO("[render-capture] frame {} queued readback total={} pending={}",
      volcando_captura_,pasos_usados_,pasos_.size());
    volcado_dibujos_.clear();
    volcando_captura_ = 0;''')
    t=once(t,'  constexpr uint32_t kBytes = kPasoAncho * kPasoAlto * 4;\n  if (!bloque_pasos_) {',
           '  if (!final && !ufc3::gpu::capture::AllowStep(volcando_captura_,origen.ancho,origen.alto)) return;\n  constexpr uint32_t kBytes = kPasoAncho * kPasoAlto * 4;\n  if (!bloque_pasos_) {')
    t=once(t,'void RenderDk::VolcarPaso(const ImagenDk& origen, uint32_t base) {',
           'void RenderDk::VolcarPaso(const ImagenDk& origen, uint32_t base, bool final) {')
    t=once(t,'    if (hechas >= capturas) {','    if (capturas > 0 && hechas >= capturas) {')
    t=once(t,'  if (!pasos_.empty()) {\n    EscribirPasos();\n  }',
           '  if (!pasos_.empty() || (bloque_pasos_ && !volcando_captura_)) {\n    EscribirPasos();\n  }')
    t=once(t,'    pasos_.erase(pasos_.begin() + i);\n  }\n}',
           '''    pasos_.erase(pasos_.begin() + i);
  }
  // Every queued copy has passed its original work fence before reaching
  // this point. Do not retain the12MiB staging block between captures.
  if(pasos_.empty() && !volcando_captura_ && bloque_pasos_){
    dkMemBlockDestroy(bloque_pasos_);bloque_pasos_=nullptr;pasos_usados_=0;
    REXLOG_INFO("[render-capture] completed readbacks drained; staging allocation released");
  }
}''')
    t=once(t,'      CerrarTrabajo();  // submitted before returning, as RefreshGuestOutput requires',
           '      if(volcando_captura_ && fuente)VolcarPaso(*fuente,base,true);\n      CerrarTrabajo();  // submitted before returning, as RefreshGuestOutput requires')
    t=once(t,'  if (const int32_t pedida = g_volcar_dibujos_captura.exchange(0, std::memory_order_relaxed)) {',
           '''  if (const unsigned capture = ufc3::gpu::capture::Poll()) {
    std::error_code error;
    std::filesystem::create_directories(rex::filesystem::GetExecutableFolder() / "capturas", error);
    if (!error) {
      g_volcar_dibujos_captura.store(int32_t(capture), std::memory_order_relaxed);
      REXLOG_INFO("[render-capture] queued single frame {}/4; intermediate pixels in capturas",capture);
    } else REXLOG_WARN("[render-capture] cannot create capture folder: {}",error.message());
  }
  if (const int32_t pedida = g_volcar_dibujos_captura.exchange(0, std::memory_order_relaxed)) {''')
    t=once(t,'#include <rex/x360/xenos.h>','#include <rex/x360/xenos.h>\n#include "packed_color.inc"')
    t=once(t,'&& formato_destino != 2 && formato_destino != 25)',
           '&& formato_destino != 2 && formato_destino != 25 && !ufc3::gpu::packed::Format(formato_destino))')
    t=once(t,'pitch_destino, formato_destino == 2 ? 0 : 2));',
           'pitch_destino, formato_destino == 2 ? 0 : ufc3::gpu::packed::Format(formato_destino) ? 1 : 2));')
    anchor='    if (guest_format == 2 || guest_format == 25) {'
    t=once(t,anchor,'''    if (ufc3::gpu::packed::Format(guest_format)) {
      const uint32_t byte_xor = uint32_t(orden)==1?1:uint32_t(orden)==2?3:uint32_t(orden)==3?2:0;
      for(uint32_t y=0;y<p.alto;++y)for(uint32_t x=0;x<p.ancho;++x){
        const uint32_t tx=uint32_t(p.x0)+x,ty=uint32_t(p.y0)+y;
        if(tx>=p.pitch || (p.alto_destino && ty>=p.alto_destino))continue;
        const uint64_t destination=uint64_t(p.base&0x1FFFFFFF)+
          uint32_t(DesplazamientoMosaico2D(int32_t(tx),int32_t(ty),p.pitch,1));
        const uint8_t* color=datos+(size_t(y)*p.ancho+x)*4;
        uint8_t swapped[4]={color[2],color[1],color[0],color[3]};
        const uint16_t word=ufc3::gpu::packed::Pack(guest_format,intercambio?swapped:color);
        for(unsigned b=0;b<2;++b){
          const uint64_t address=(destination+b)^byte_xor;
          if(address<kMemoriaFisica)fisica[address]=uint8_t(word>>(b*8));
        }
      }
      ++lecturas_escritas_;
      continue;
    }
''' + anchor)
    return t
def texturas(t):
    t=once(t,'#include <rex/x360/xenos.h>','#include <rex/x360/xenos.h>\n#include "packed_color.inc"')
    t=once(t,'    case 15:  // k_4_4_4_4:', '''    case 3: // k_1_5_5_5: expand for filterable RGBA8, as the existing RGBA4 path.
    case 4: // k_5_6_5
    case 15:  // k_4_4_4_4:''')
    # A missing W channel of RGB565 replicates B, as the Xenos texture loader.
    t=once(t,'f = {DkImageFormat_RGBA8_Unorm, 1, 2, 2, kSwizzleRGBA, false, true};',
           'f = {DkImageFormat_RGBA8_Unorm, 1, 2, 2, formato==4 ? uint16_t((1<<3)|(2<<6)|(2<<9)) : kSwizzleRGBA, false, true};')
    t=once(t,'        ExpandirRgba4(temporal_.data()', '        ufc3::gpu::packed::Expand(formato, temporal_.data()')
    t=once(t,'      return VistaDe(*resuelta, swizzle, channels, gamma);',
           '''      const uint16_t packed_channels=(f[1]&63)==4 ? (resuelta->intercambio_rb ? uint16_t(2|(1<<3)) : uint16_t((1<<3)|(2<<6)|(2<<9))) : channels;
      return VistaDe(*resuelta, swizzle, packed_channels, gamma);''')
    return t
def dibujos(t):
    t=once(t,'#include <rex/cvar.h>','#include <rex/cvar.h>\n#include "render_capture.inc"')
    # Use the existing per-fetch word's spare bits for exp_adjust. Keep zero
    # sign modes when unsigned; the exponent still applies in that case.
    t=once(t,'  if (!modos) {\n    return 0;\n  }',
           '  const uint32_t exponent_bits = ((fetch[3] >> 13) & 63u) << 16;\n  if (!modos) {\n    return exponent_bits;\n  }')
    t=once(t,'  return modos | (ancho << 8);',
           '  return modos | (ancho << 8) | exponent_bits;')
    # The slow upload copied sizeof(compartidas)=768 into a 512-byte reservation.
    t=once(t,'constexpr uint32_t kUboBytesCompartidas = 32 * 16;',
           'constexpr uint32_t kUboBytesCompartidas = 48 * 16; // all 192 shared words, including sign descriptors')
    # Bounded data collection in the existing log; no alteration of the game's shaders.
    anchor='  const uint32_t necesarios = bytes_vertices + bytes_indices + 16 + 3 * DK_UNIFORM_BUF_ALIGNMENT +'
    t=once(t,anchor,'''  if (ps && (ps->numero==136 || ps->numero==334)) {
    ufc3::gpu::capture::Arm();
    static uint32_t samples=0;
    if(samples<8){
      ++samples;
      REXLOG_INFO("[skin-material] sample={} PS={} VS={} mask={:08X} blend={:08X} color={:08X} depth={:08X} magenta={}",
        samples,ps->numero,p.vs->numero,r[gr::XE_GPU_REG_RB_COLOR_MASK],r[gr::XE_GPU_REG_RB_BLENDCONTROL0],
        r[gr::XE_GPU_REG_RB_COLORCONTROL],r[gr::XE_GPU_REG_RB_DEPTHCONTROL],REXCVAR_GET(deko_diagnostico_magenta));
      REXLOG_INFO("[skin-material] color_info={:08X},{:08X},{:08X},{:08X}",
        r[gr::XE_GPU_REG_RB_COLOR_INFO],r[gr::XE_GPU_REG_RB_COLOR1_INFO],
        r[gr::XE_GPU_REG_RB_COLOR2_INFO],r[gr::XE_GPU_REG_RB_COLOR3_INFO]);
      for(uint32_t c : {141u,142u,143u,155u,156u,158u,162u,170u,183u,185u,190u,195u,213u,222u}){
        float value[4];std::memcpy(value,r+kRegConstantesPs+c*4,16);
        REXLOG_INFO("[skin-material] c{}={:.7g},{:.7g},{:.7g},{:.7g}",c,value[0],value[1],value[2],value[3]);
      }
      for(const SamplerShader& sampler:ps->samplers){
        if(sampler.registro>=16)continue;
        const auto* f=r+kRegFetch+sampler.registro*6;
        REXLOG_INFO("[skin-material] t{}={:08X},{:08X},{:08X},{:08X},{:08X},{:08X}",
          sampler.registro,f[0],f[1],f[2],f[3],f[4],f[5]);
      }
    }
  }
''' + anchor)
    return t
