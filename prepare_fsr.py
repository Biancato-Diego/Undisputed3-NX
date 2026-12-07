from prepare_material_formats import once
def header(t):
 t=once(t,'#include <deko3d.h>','#include <deko3d.h>\n#include "packet_upload_cache.inc"')
 t=once(t,'  std::array<std::unique_ptr<DkShader>, 8> rampas_{};','  std::array<std::unique_ptr<DkShader>, 16> rampas_{};')
 t=once(t,'  std::array<bool, 8> rampas_intentadas_{};','  std::array<bool, 16> rampas_intentadas_{};')
 return once(t,'  ImagenDk rampa_tabla_;','  ufc3::gpu::packet_cache::Cache packet_upload_cache_;\n  ImagenDk fsr_input_image_,fsr_easu_image_,fsr_rcas_image_;\n  uint32_t texture_quality_previous_=~0u;\n  DkShader fsr_easu_shader_{},fsr_rcas_shader_{};\n  bool fsr_attempted_=false,fsr_loaded_=false;\n  uint64_t fsr_log_key_=~0ull;\n  ImagenDk rampa_tabla_;')
def destinos(t):
 t=once(t,'presentador->RefreshGuestOutput(w, h, 1280, 720,','presentador->RefreshGuestOutput(1280, 720, 1280, 720,')
 # Bit8 omits the game gamma table only for the final copy of an image whose
 # gamma was already applied before EASU. No double gamma or native RCAS.
 t=once(t,'  variante &= 7;','  variante &= 15;')
 t=once(t,'  glsl += rampa_gamma_ ? "#define RAMPA 1\\n" : "#define RAMPA 0\\n";',
        '  glsl += (rampa_gamma_ && !(variante & 8)) ? "#define RAMPA 1\\n" : "#define RAMPA 0\\n";')
 t=once(t,'#include "overlay_draw.inc"','#include "overlay_draw.inc"\n#include "fsr_shaders.inc"')
 # Sampling must cover the visible rectangle, not the padded allocation. The
 # old native-only presenter used input dimensions as output UV increments.
 t=once(t,'  vec2 paso = rampa.inverso.xy;','  vec2 paso = rampa.inverso.zw;')
 t=once(t,'  vec2 uv = (vec2(uvec2(pixel)) + 0.5) * rampa.inverso.xy;','  vec2 uv = (vec2(uvec2(pixel)) + 0.5) / vec2(rampa.desplazamiento.zw);')
 sa=t.index('constexpr const char* kFsRampa');sb=t.index('constexpr const char* kFsCopiaColor',sa)
 shader=t[sa:sb].replace('textureLod(origen,','Source(')
 shader=once(shader,'const vec3 kPesosLuma = vec3(0.299, 0.587, 0.114);','''const vec3 kPesosLuma = vec3(0.299, 0.587, 0.114);
vec4 Source(vec2 uv,float lod){
 vec2 halfTexel=0.5*rampa.inverso.zw;
 vec2 end=rampa.inverso.xy*vec2(rampa.desplazamiento.zw)-halfTexel;
 return textureLod(origen,clamp(uv,halfTexel,end),lod);
}''')
 t=t[:sa]+shader+t[sb:]
 t=once(t,'  const uint32_t ranura = VistaDe(origen, 0x688 /* RGBA */, 0x688);','  uint32_t ranura = VistaDe(origen, 0x688 /* RGBA */, 0x688);')
 a=t.index('bool RenderDk::PintarSalida');b=t.index('bool RenderDk::Presentar',a)
 section=t[a:b]
 section=once(section,'  const bool fxaa = hooks_.Fxaa();',
     '  const bool fsr_aa_required=ufc3::gpu::overlay::fsr.load()&&ancho<ancho_salida&&alto<alto_salida&&!ufc3::gpu::overlay::edge_aa.load();\n  const bool fxaa = ufc3::gpu::overlay::fxaa.load() || hooks_.Fxaa() || fsr_aa_required;')
 section=once(section,'  const int32_t desplazamiento[4] = {0, 0, 0, 0};','  const int32_t desplazamiento[4] = {0, 0, int32_t(ancho_salida), int32_t(alto_salida)};')
 section=once(section,'  const float inverso[4] = {1.0f / float(std::max(ancho, 1u)), 1.0f / float(std::max(alto, 1u)), 0.0f, 0.0f};','  const float inverso[4] = {float(ancho)/float(ancho_salida)/float(origen.ancho), float(alto)/float(alto_salida)/float(origen.alto), 1.f/float(origen.ancho), 1.f/float(origen.alto)};')
 section=once(section,'  const DkShader* shaders[2] = {&vs_salida_, fs};','  #include "fsr_pass.inc"\n  const DkShader* shaders[2] = {&vs_salida_, fs};')
 t=t[:a]+section+t[b:]
 t=once(t,'const vec3 kPesosLuma = vec3(0.299, 0.587, 0.114);',')";\nconstexpr const char* kFsRampaTail=R"(\nconst vec3 kPesosLuma = vec3(0.299, 0.587, 0.114);')
 t=once(t,'  glsl += kFsRampa;','  glsl += kFsRampa;\n  glsl += kFsRampaTail;')
 return t
