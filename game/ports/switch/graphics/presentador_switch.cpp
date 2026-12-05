// rex::deko3d (from nfsmw-nx): provider, presenter and immediate drawer. See rex/ui/deko3d/presentador.h.

#include <rex/ui/deko3d/presentador.h>

#include <rex/cvar.h>
#include <rex/logging.h>
#include <rex/logging/api.h>
#include <rex/ui/surface_switch.h>

#include <switch.h>
#include "overlay_state.inc"
#include "display_interval.inc"

#include <algorithm>
#include <cstddef>
#include <cstring>
#include <vector>

REXCVAR_DEFINE_BOOL(deko_zcull, true, "deko3d",
                    "The GPU's hierarchical depth cull (ZCULL) on the graphics queue. Testing: Halo 3 tests depth "
                    "GREATER_EQUAL (reversed depth), which a ZCULL set up for LESS would cull wrongly")
    .lifecycle(rex::cvar::Lifecycle::kInitOnly);

namespace rex::deko3d {
namespace {

using rex::ui::Presenter;

// ---- Shaders of the presenter and the drawer (GLSL compiled by uam at start, on the compile worker)

// A rectangle from gl_VertexID (a triangle strip): its corners in clip space (x0, y0, x1, y1, y up) and the texture
// coordinates that go with them.
constexpr char kVsCopia[] = R"(#version 460
layout(std140, binding = 0) uniform Copia { vec4 destino; vec4 origen; } c;
layout(location = 0) out vec2 v_uv;
void main() {
  vec2 t = vec2(float(gl_VertexID & 1), float((gl_VertexID >> 1) & 1));
  gl_Position = vec4(mix(c.destino.xy, c.destino.zw, t), 0.0, 1.0);
  v_uv = mix(c.origen.xy, c.origen.zw, t);
}
)";
constexpr char kFsCopia[] = R"(#version 460
layout(binding = 0) uniform sampler2D salida;
layout(location = 0) in vec2 v_uv;
layout(location = 0) out vec4 o;
void main() { o = vec4(texture(salida, v_uv).rgb, 1.0); }
)";
// Dear ImGui's vertices: position in the drawer's coordinate space (y down), texture coordinate, RGBA8 color.
constexpr char kVsUi[] = R"(#version 460
layout(std140, binding = 0) uniform Proyeccion { vec4 escala_desplazamiento; } p;
layout(location = 0) in vec2 a_pos;
layout(location = 1) in vec2 a_uv;
layout(location = 2) in vec4 a_color;
layout(location = 0) out vec2 v_uv;
layout(location = 1) out vec4 v_color;
void main() {
  gl_Position = vec4(a_pos * p.escala_desplazamiento.xy + p.escala_desplazamiento.zw, 0.0, 1.0);
  v_uv = a_uv;
  v_color = a_color;
}
)";
constexpr char kFsUi[] = R"(#version 460
layout(binding = 0) uniform sampler2D tex;
layout(location = 0) in vec2 v_uv;
layout(location = 1) in vec4 v_color;
layout(location = 0) out vec4 o;
void main() { o = texture(tex, v_uv) * v_color; }
)";

bool CompilarPropio(ProveedorDeko3d& proveedor, Nucleo& nucleo, DkShader& shader, bool vertices, const char* glsl,
                    const char* nombre) {
  Compilador::Resultado r = proveedor.compilador().Compilar(vertices, glsl);
  if (!r.ok) {
    Registro("[dk] el shader propio %s no compila: %s", nombre, r.log.c_str());
    return false;
  }
  return nucleo.CargarShader(shader, r.dksh, nombre);
}

void EstadoSinProfundidad(DkCmdBuf c, bool mezcla) {
  DkRasterizerState rs;
  dkRasterizerStateDefaults(&rs);
  rs.cullMode = DkFace_None;
  DkColorState cs;
  dkColorStateDefaults(&cs);
  dkColorStateSetBlendEnable(&cs, 0, mezcla);
  DkColorWriteState cws;
  dkColorWriteStateDefaults(&cws);
  DkDepthStencilState ds;
  dkDepthStencilStateDefaults(&ds);
  ds.depthTestEnable = false;
  ds.depthWriteEnable = false;
  DkBlendState bs;
  dkBlendStateDefaults(&bs);
  bs.srcColorBlendFactor = DkBlendFactor_SrcAlpha;
  bs.dstColorBlendFactor = DkBlendFactor_InvSrcAlpha;
  bs.srcAlphaBlendFactor = DkBlendFactor_One;
  bs.dstAlphaBlendFactor = DkBlendFactor_InvSrcAlpha;
  dkCmdBufBindRasterizerState(c, &rs);
  dkCmdBufBindColorState(c, &cs);
  dkCmdBufBindColorWriteState(c, &cws);
  dkCmdBufBindDepthStencilState(c, &ds);
  dkCmdBufBindBlendState(c, 0, &bs);
}

void Encuadre(DkCmdBuf c, uint32_t ancho, uint32_t alto) {
  const DkViewport vp = {0, 0, float(ancho), float(alto), 0, 1};
  const DkScissor tijera = {0, 0, ancho, alto};
  dkCmdBufSetViewports(c, 0, &vp, 1);
  dkCmdBufSetScissors(c, 0, &tijera, 1);
}

DkSamplerDescriptor DescriptorSampler(DkFilter filtro, DkWrapMode envoltura) {
  DkSampler s;
  dkSamplerDefaults(&s);
  s.minFilter = s.magFilter = filtro;
  s.wrapMode[0] = s.wrapMode[1] = s.wrapMode[2] = envoltura;
  DkSamplerDescriptor d;
  dkSamplerDescriptorInitialize(&d, &s);
  return d;
}

// The UI drawers paint the swapchain image the presenter has just painted the guest output into.
class ContextoUIDeko3d final : public rex::ui::UIDrawContext {
 public:
  ContextoUIDeko3d(Presenter& presentador, uint32_t ancho, uint32_t alto, DkImage& destino)
      : UIDrawContext(presentador, ancho, alto), destino(destino) {}
  DkImage& destino;
};

// ---- The presenter

class PresentadorDeko3d final : public Presenter {
 public:
  PresentadorDeko3d(ProveedorDeko3d& proveedor, HostGpuLossCallback perdida)
      : Presenter(perdida), proveedor_(proveedor) {}

  ~PresentadorDeko3d() override {
    // The standalone app paints on main; no desktop paint worker exists.  // its thread calls PaintAndPresentImpl (presenter.h)
    {
      std::lock_guard<std::mutex> cerrojo(captura_candado_);
      captura_.Destruir();
    }
    cadena_.Destruir();
    proveedor_.dispositivo().EsperarInactiva();
    for (ImagenSalida& s : salidas_) {
      proveedor_.dispositivo().DestruirBloque(s.memoria);
      s.memoria = nullptr;
    }
    nucleo_.Destruir();
  }

  bool Inicializar() {
    ConfigNucleo config;
    config.ranuras = 3;
    config.mb_subida = 1;
    config.kb_comandos = 256;
    config.mb_codigo = 1;
    config.mb_trozo_imagenes = 1;
    config.descriptores_imagen = kGuestOutputMailboxSize;
    config.descriptores_sampler = 1;
    config.kb_consultas = 4;
    nucleo_.Crear(proveedor_.dispositivo(), config);
    if (!CompilarPropio(proveedor_, nucleo_, vs_, true, kVsCopia, "presentador_vs") ||
        !CompilarPropio(proveedor_, nucleo_, fs_, false, kFsCopia, "presentador_fs")) {
      return false;
    }
    // The sampler of the guest output, once
    nucleo_.EmpezarTrabajo(++trabajo_);
    const DkSamplerDescriptor sampler = DescriptorSampler(DkFilter_Linear, DkWrapMode_ClampToEdge);
    dkCmdBufPushData(nucleo_.comandos(), nucleo_.DescriptoresSampler(), &sampler, sizeof(sampler));
    nucleo_.TerminarTrabajo();
    return InitializeCommonSurfaceIndependent();
  }

  rex::ui::Surface::TypeFlags GetSupportedSurfaceTypes() const override {
    return rex::ui::kViNWindowFlag;
  }

  // The PNG captures (nfsmw_captura_cada_s): the latest guest output, copied to CPU memory with its own command
  // buffer (any thread may call this, Presenter's contract) and turned from RGB10A2 into R8 G8 B8 X8.
  bool CaptureGuestOutput(rex::ui::RawImage& image_out) override {
    std::lock_guard<std::mutex> cerrojo(captura_candado_);
    uint32_t indice;
    GuestOutputProperties propiedades;
    std::unique_lock<std::mutex> consumidor(ConsumeGuestOutput(indice, &propiedades, nullptr));
    if (indice == UINT32_MAX) {
      return false;
    }
    ImagenSalida& s = salidas_[indice];
    const uint32_t ancho = std::min(propiedades.frontbuffer_width, s.ancho);
    const uint32_t alto = std::min(propiedades.frontbuffer_height, s.alto);
    if (!s.memoria || !ancho || !alto) {
      return false;
    }
    const uint32_t bytes = ancho * alto * 4;
    if (!captura_.dispositivo()) {
      ConfigNucleo config;
      config.ranuras = 1;
      config.mb_subida = 1;
      config.kb_comandos = 64;
      config.mb_codigo = 1;
      config.mb_trozo_imagenes = 1;
      config.descriptores_imagen = 1;
      config.descriptores_sampler = 1;
      config.kb_consultas = 4;
      captura_.Crear(proveedor_.dispositivo(), config);
    }
    if (captura_bytes_ < bytes) {
      // A read-back block (CPU-cached, GPU-uncached); the old one goes when the Nucleo does.
      captura_bytes_ = (bytes + 0xFFFF) & ~0xFFFFu;
      captura_bloque_ = captura_.CrearBloqueLectura(captura_bytes_, "captura de la salida");
    }
    dkMemBlockFlushCpuCache(captura_bloque_, 0, bytes);  // before the GPU writes it
    captura_.EmpezarTrabajo(++captura_trabajo_);
    DkCmdBuf c = captura_.comandos();
    dkCmdBufBarrier(c, DkBarrier_Full, DkInvalidateFlags_Image);  // what the ring thread wrote into it
    DkImageView v;
    dkImageViewDefaults(&v, &s.imagen);
    const DkImageRect rect = {0, 0, 0, ancho, alto, 1};
    const DkCopyBuf destino = {dkMemBlockGetGpuAddr(captura_bloque_), ancho * 4, ancho * 4 * alto};
    dkCmdBufCopyImageToBuffer(c, &v, &rect, &destino, 0);
    dkCmdBufBarrier(c, DkBarrier_Full, DkInvalidateFlags_L2Cache);
    captura_.TerminarTrabajo();
    captura_.EsperarGpu();
    consumidor.unlock();
    dkMemBlockFlushCpuCache(captura_bloque_, 0, bytes);  // and before the CPU reads it
    const uint32_t* texeles = static_cast<const uint32_t*>(dkMemBlockGetCpuAddr(captura_bloque_));
    image_out.width = ancho;
    image_out.height = alto;
    image_out.stride = size_t(ancho) * 4;
    image_out.data.resize(size_t(bytes));
    uint8_t* salida = image_out.data.data();
    for (uint32_t i = 0; i < ancho * alto; ++i) {
      const uint32_t t = texeles[i];
      salida[i * 4 + 0] = uint8_t(((t & 0x3FF) * 255 + 511) / 1023);
      salida[i * 4 + 1] = uint8_t((((t >> 10) & 0x3FF) * 255 + 511) / 1023);
      salida[i * 4 + 2] = uint8_t((((t >> 20) & 0x3FF) * 255 + 511) / 1023);
      salida[i * 4 + 3] = 0xFF;
    }
    return true;
  }

 protected:
  SurfacePaintConnectResult ConnectOrReconnectPaintingToSurfaceFromUIThread(
      rex::ui::Surface& superficie, uint32_t ancho, uint32_t alto, bool was_paintable,
      bool& is_vsync_implicit_out) override {
    (void)was_paintable;
    is_vsync_implicit_out = false;  // swap interval 0, as the Vulkan path's IMMEDIATE
    if (superficie.GetType() != rex::ui::kViNWindowType) {
      return SurfacePaintConnectResult::kFailureSurfaceUnusable;
    }
    NWindow* ventana = static_cast<rex::ui::ViNWindowSurface&>(superficie).window();
    if (cadena_.creada() && ventana == ventana_ && ancho == cadena_.ancho() && alto == cadena_.alto()) {
      return SurfacePaintConnectResult::kSuccessUnchanged;
    }
    cadena_.Destruir();
    ventana_ = ventana;
    cadena_.Crear(proveedor_.dispositivo(), ancho, alto, 0, ventana);
    display_interval_.Reset();
    REXLOG_INFO("[deko3d] presentador: cadena de {}x{} en la ventana del sistema", ancho, alto);
    return SurfacePaintConnectResult::kSuccess;
  }

  void DisconnectPaintingFromSurfaceFromUIThreadImpl() override { cadena_.Destruir(); }

  bool RefreshGuestOutputImpl(uint32_t mailbox_index, uint32_t ancho, uint32_t alto,
                              std::function<bool(GuestOutputRefreshContext& context)> refresher,
                              bool& is_8bpc_out_ref) override {
    ImagenSalida& s = salidas_[mailbox_index];
    std::lock_guard<std::mutex> slot_lock(s.mutex);
    if (s.read_pending) {
      while (dkFenceWait(&s.last_read, 2'000'000'000ll) != DkResult_Success)
        proveedor_.dispositivo().ComprobarCola("async output slot reuse");
      s.read_pending = false;
    }
    if (!s.memoria || s.ancho != ancho || s.alto != alto) {
      Dispositivo& d = proveedor_.dispositivo();
      if (s.memoria) {
        // Another size: the GPU may still be writing or reading the old image
        d.EsperarInactiva();
        d.DestruirBloque(s.memoria);
        s.memoria = nullptr;
      }
      DkImageLayoutMaker m;
      dkImageLayoutMakerDefaults(&m, d.dispositivo());
      m.flags = DkImageFlags_UsageRender | DkImageFlags_HwCompression;
      m.format = kFormatoSalida;
      m.dimensions[0] = ancho;
      m.dimensions[1] = alto;
      ArreglarTamanoDeTesela(m, alto);
      DkImageLayout disposicion;
      dkImageLayoutInitialize(&disposicion, &m);
      char nombre[48];
      std::snprintf(nombre, sizeof(nombre), "salida del juego %u (%ux%u)", mailbox_index, ancho, alto);
      s.memoria = d.CrearBloque(uint32_t(dkImageLayoutGetSize(&disposicion)),
                                DkMemBlockFlags_GpuCached | DkMemBlockFlags_Image, nombre);
      dkImageInitialize(&s.imagen, &disposicion, s.memoria, 0);
      s.ancho = ancho;
      s.alto = alto;
      s.version = siguiente_version_++;
    }
    ContextoSalidaDeko3d contexto(is_8bpc_out_ref, s.imagen, ancho, alto, s.version);
    return refresher(contexto);
  }

  PaintResult PaintAndPresentImpl(bool execute_ui_drawers) override {
    if (!cadena_.creada()) {
      return PaintResult::kNotPresentedConnectionOutdated;
    }
    display_interval_.Update(ufc3::gpu::overlay::vsync.load(),[&](int interval){
      const Result rc=nwindowSetSwapInterval(ventana_,uint32_t(interval));
      if(R_FAILED(rc)){REXLOG_WARN("[display-vsync] apply failed interval={} result={:08X}",interval,rc);return false;}
      REXLOG_INFO("[display-vsync] applied interval={} (three swapchain images; guest vblank unchanged)",interval);
      return true;
    });
    const int imagen = cadena_.Adquirir();
    const uint32_t ancho = cadena_.ancho(), alto = cadena_.alto();
    nucleo_.EmpezarTrabajo(++trabajo_);
    DkCmdBuf c = nucleo_.comandos();
    nucleo_.BindDescriptores();
    nucleo_.InvalidarCodigoSiHaceFalta();
    DkImageView vista;
    dkImageViewDefaults(&vista, &cadena_.Imagen(imagen));
    dkCmdBufBindRenderTarget(c, &vista, nullptr);
    Encuadre(c, ancho, alto);
    dkCmdBufClearColorFloat(c, 0, DkColorMask_RGBA, 0, 0, 0, 1);  // the letterbox

    GuestOutputProperties propiedades;
    GuestOutputPaintConfig configuracion;
    uint32_t indice;
    {
      std::unique_lock<std::mutex> consumidor(ConsumeGuestOutput(indice, &propiedades, &configuracion));
    }
    std::unique_lock<std::mutex> slot_lock;
    if (indice != UINT32_MAX) slot_lock = std::unique_lock<std::mutex>(salidas_[indice].mutex);
    // The mailbox does not give the refresher this image again until a newer one has been acquired, and an image
    // is only destroyed (a new size) after the GPU is idle: it can be used after leaving the lock.
    if (indice != UINT32_MAX) {
      ImagenSalida& s = salidas_[indice];
      const GuestOutputPaintFlow flujo =
          GetGuestOutputPaintFlow(propiedades, ancho, alto, 16384, 16384, configuracion);
      if (flujo.effect_count && s.memoria) {
        uint32_t invalidar = DkInvalidateFlags_Image;
        if (s.version_descriptor != s.version) {
          DkImageView v;
          dkImageViewDefaults(&v, &s.imagen);
          DkImageDescriptor d;
          dkImageDescriptorInitialize(&d, &v, false, false);
          dkCmdBufPushData(c, nucleo_.DescriptoresImagen() + indice * sizeof(d), &d, sizeof(d));
          s.version_descriptor = s.version;
          invalidar |= DkInvalidateFlags_Descriptors;
        }
        // The ring thread's writes into the image end before it is sampled (the GPU overlaps submissions)
        dkCmdBufBarrier(c, DkBarrier_Fragments, invalidar);
        const auto [salida_ancho, salida_alto] = flujo.effect_output_sizes[flujo.effect_count - 1];
        const float x0 = float(flujo.output_x) / float(ancho) * 2 - 1;
        const float x1 = float(flujo.output_x + int32_t(salida_ancho)) / float(ancho) * 2 - 1;
        const float y0 = 1 - float(flujo.output_y) / float(alto) * 2;
        const float y1 = 1 - float(flujo.output_y + int32_t(salida_alto)) / float(alto) * 2;
        const float u1 = float(propiedades.frontbuffer_width) / float(s.ancho);
        const float v1 = float(propiedades.frontbuffer_height) / float(s.alto);
        const float datos[8] = {x0, y0, x1, y1, 0, 0, u1, v1};
        const Subida ubo = nucleo_.Reservar(sizeof(datos), DK_UNIFORM_BUF_ALIGNMENT);
        if (ubo) {
          std::memcpy(ubo.cpu, datos, sizeof(datos));
          EstadoSinProfundidad(c, false);
          dkCmdBufBindVtxAttribState(c, nullptr, 0);
          dkCmdBufBindVtxBufferState(c, nullptr, 0);
          const DkShader* par[] = {&vs_, &fs_};
          dkCmdBufBindShaders(c, DkStageFlag_GraphicsMask, par, 2);
          dkCmdBufBindUniformBuffer(c, DkStage_Vertex, 0, ubo.gpu, sizeof(datos));
          const DkResHandle h = dkMakeTextureHandle(indice, 0);
          dkCmdBufBindTextures(c, DkStage_Fragment, 0, &h, 1);
          dkCmdBufDraw(c, DkPrimitive_TriangleStrip, 4, 1, 0, 0);
        }
      }
    }
    if (indice != UINT32_MAX && salidas_[indice].memoria) {
      dkCmdBufSignalFence(c, &salidas_[indice].last_read, true);
      salidas_[indice].read_pending = true;
    }
    nucleo_.TerminarTrabajo();

    if (execute_ui_drawers) {
      ContextoUIDeko3d contexto(*this, ancho, alto, cadena_.Imagen(imagen));
      ExecuteUIDrawersFromUIThread(contexto);
    }
    cadena_.Presentar(imagen);
    if (indice!=UINT32_MAX && salidas_[indice].memoria) {
      static uint32_t displayed=0;
      if (++displayed<=8) REXLOG_INFO("[gpu] display presented guest image #{} ({}x{}, version {})",
          displayed,salidas_[indice].ancho,salidas_[indice].alto,salidas_[indice].version);
    }
    // Release only after the commands using this image have been submitted.
    if (slot_lock.owns_lock()) slot_lock.unlock();
    return PaintResult::kPresented;
  }

 private:
  struct ImagenSalida {
    std::mutex mutex;
    DkFence last_read{};
    bool read_pending = false;
    DkMemBlock memoria = nullptr;
    DkImage imagen{};
    uint32_t ancho = 0, alto = 0;
    uint64_t version = 0;
    uint64_t version_descriptor = 0;  // the image whose descriptor is in the table (paint thread only)
  };

  ProveedorDeko3d& proveedor_;
  Nucleo nucleo_;  // the painting thread's
  Presentacion cadena_;
  ufc3::gpu::DisplayInterval display_interval_;
  NWindow* ventana_ = nullptr;
  DkShader vs_{}, fs_{};
  uint64_t trabajo_ = 0;
  std::array<ImagenSalida, kGuestOutputMailboxSize> salidas_{};
  uint64_t siguiente_version_ = 1;
  // CaptureGuestOutput's own recorder and read-back memory
  std::mutex captura_candado_;
  Nucleo captura_;
  DkMemBlock captura_bloque_ = nullptr;
  uint32_t captura_bytes_ = 0;
  uint64_t captura_trabajo_ = 0;
};

}  // namespace

// ---- The provider

std::unique_ptr<ProveedorDeko3d> ProveedorDeko3d::Crear() {
  static const bool zcull = REXCVAR_GET(deko_zcull);
  // The core's lines (device, memory blocks, uam, errors) into the game's log, logs/nfsmw_NNN.log next to the NRO.
  // A deko3d failure ends the process: the core flushes before every creation and before Fatal.
  FijarRegistro([](const char* linea) { REXLOG_INFO("{}", linea); }, [] { rex::FlushLogging(); });
  std::unique_ptr<ProveedorDeko3d> p(new ProveedorDeko3d());
  p->dispositivo_.Crear(zcull);
  p->compilador_ = std::make_unique<Compilador>();
  return p;
}

ProveedorDeko3d::~ProveedorDeko3d() {
  compilador_.reset();
  dispositivo_.Destruir();
}

std::unique_ptr<rex::ui::Presenter> ProveedorDeko3d::CreatePresenter(
    rex::ui::Presenter::HostGpuLossCallback host_gpu_loss_callback) {
  auto p = std::make_unique<PresentadorDeko3d>(*this, host_gpu_loss_callback);
  if (!p->Inicializar()) {
    REXLOG_ERROR("[deko3d] No se pudo inicializar el presentador");
    return nullptr;
  }
  return p;
}

std::unique_ptr<rex::ui::ImmediateDrawer> ProveedorDeko3d::CreateImmediateDrawer() {
  return nullptr;  // No desktop overlay in the standalone homebrew.
}

}  // namespace rex::deko3d
