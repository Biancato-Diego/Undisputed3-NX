#define UFC3_DEKO3D 1
#include "shader_state.inc"
#include "shader_reload.inc"
#include "shader_identification.inc"
#include "pm4_constant_block.inc"
extern "C" void Ufc3ReportCpuBulk();
extern "C" void Ufc3ReportFenceWait();
#include "render_capture.inc"
#include "async_present.inc"
#include "idle_paint.inc"
#include "me_init_packet.inc"
#include "bootstrap_packets.inc"
// dantes-inferno-nx - the game's graphics system on the Switch.
//
// Copied from halo3/src/halo3_gpu.cpp: nothing in it is about Halo 3. Once a second game uses it, it belongs in sdk/.
//
// What it does
//   Stands in for the Xbox 360 GPU, so the game runs past its first frame. The game's own Direct3D keeps
//   running unchanged and writes its list of GPU commands (the PM4 ring). A thread reads that list and does
//   what the game waits for:
//     1. MMIO registers at 0x7FC80000, with the fixed values the SDK's emulation returns;
//     2. the ring read pointer, written back where the game watches it (it spins on it to know how much
//        room is left);
//     3. interrupts: vblank, and PM4_INTERRUPT packets (the GPU reached that point of the ring);
//     4. GPU writes to memory (MEM_WRITE, COND_WRITE, REG_TO_MEM, EVENT_WRITE_*, scratch registers), as in
//        the SDK's graphics/command_processor.cpp. Occlusion queries report 1000 samples, like the SDK.
//   5. (deko3d build) the minimal renderer: IM_LOAD / IM_LOAD_IMMEDIATE tell which translated shader is loaded
//      (ufc3_shaders.h), and each draw goes to the SDK's deko3d backend (rex::x360::RenderDk) as a PeticionDibujo
//      with the register mirror; resolves and clears go to its Copiar, and each Swap presents the frontbuffer
//      that fetch constant 0 describes. A draw whose VS or PS is not identified is skipped and counted.
//
// Presentation (the deko3d build): the SDK's deko3d provider and presenter (rex/ui/deko3d/presentador.h). ReXApp
// sees them and sets up the window and the ImGui overlay as usual; until the renderer refreshes the guest output,
// the presenter paints black under the overlay.
//
// Without it the runtime drops the game's Vd* calls ("no GPU emulation loaded") and the render thread waits
// forever for a GPU that never reads its commands.

#include "ufc3_gpu.h"
#include <rex/ui/deko3d/compilador.h>

#include <algorithm>
#include <cmath>
#include <array>
#include <atomic>
#include <chrono>
#include <condition_variable>
#include <cstring>
#include <iterator>
#include <mutex>
#include <vector>

#include <rex/graphics/registers.h>
#include <rex/graphics/xenos.h>
#include <rex/kernel/xboxkrnl/video.h>
#include <rex/logging.h>
#include <rex/memory/utils.h>
#include <rex/system/function_dispatcher.h>
#include <rex/system/kernel_state.h>
#include <rex/system/xmemory.h>
#include <rex/system/xobject.h>
#include <rex/system/xthread.h>
#include <rex/system/xtypes.h>
#include <rex/system/xvideo.h>
#include <rex/thread.h>
#include <rex/types.h>
#include <rex/ui/graphics_provider.h>
#include <rex/ui/presenter.h>
#include <rex/ui/surface_switch.h>
#include <rex/system/mmio_handler.h>

#if UFC3_DEKO3D
#include <unordered_map>
#include <unordered_set>
#include <cstdio>
#include <string>
#include <filesystem>

#include <rex/cvar.h>
#include <rex/filesystem.h>
#include <rex/ui/deko3d/presentador.h>
#include <rex/x360/decodificador.h>
#include <rex/x360/deko/destinos.h>
#include <rex/x360/destinos.h>
#include <rex/x360/peticion.h>

#include "ufc3_shaders.h"

// xxHash reads with memcpy under GCC's strict aliasing (see shaders/ds_shader_library.cpp).
#undef XXH_FORCE_MEMORY_ACCESS
#define XXH_FORCE_MEMORY_ACCESS 0
#define XXH_INLINE_ALL
#include <xxhash.h>

// The SDK renderer's shadow-pass shortcuts (sdk/src/x360/deko/destinos.cpp; the SDK keeps their nfsmw_ names): both
// drop colorless draws that alpha-test or discard, which here are ordinary depth-only draws. Off for Dead Space 2.
REXCVAR_DECLARE(bool, nfsmw_sombras_sin_vegetacion);
REXCVAR_DECLARE(bool, nfsmw_nativo_ps_solo_alfa);
// The renderer's shadow-map depth bias, given when the game sets none: Dead Space 2's shadow maps are 960 wide.
REXCVAR_DECLARE(int32_t, nfsmw_dk_sombras_sesgo_pitch);
// The renderer's sampled change checks of geometry and textures stay at the SDK's defaults (sampled). Full fingerprints
// were tried against the streaks (which were the vertex index and the computed-index fetches, not stale vertices):
// they hashed 14-20 MB of vertices a frame and the ring thread went from 9 % to 40 % of a core.
REXCVAR_DECLARE(bool, nfsmw_dk_geometria_muestreo);
REXCVAR_DECLARE(int32_t, nfsmw_dk_perfil_gpu_s);  // the renderer's periodic GPU profile: off (each was a hitch)
#endif

REXCVAR_DECLARE(bool, host_present_from_non_ui_thread);
REXCVAR_DECLARE(int32_t, nfsmw_nativo_sombras_sesgo_pendiente);
REXCVAR_DECLARE(int32_t, deko_volcar_pasos);
REXCVAR_DECLARE(bool, nfsmw_nativo_pcf_barato);
REXCVAR_DECLARE(bool, nfsmw_nativo_saltar_invisibles);
REXCVAR_DECLARE(bool, nfsmw_nativo_sin_desenfoque);
REXCVAR_DECLARE(bool, nfsmw_nativo_z_temprana);
REXCVAR_DECLARE(bool, nfsmw_nativo_cielo_aplazado);
REXCVAR_DECLARE(bool, nfsmw_nativo_sin_ps_sin_color);
REXCVAR_DECLARE(bool, nfsmw_nativo_sombra_minimo);
REXCVAR_DECLARE(bool, nfsmw_nativo_frontal_perezoso);
REXCVAR_DECLARE(bool, nfsmw_dk_geometria_muestreo);
REXCVAR_DECLARE(bool, nfsmw_dk_compilar_en_fondo);
namespace ufc3::gpu {
namespace {

namespace xenos = rex::graphics::xenos;
using rex::X_STATUS;  // X_STATUS_SUCCESS and X_STATUS_UNSUCCESSFUL need it too
using Clock = std::chrono::steady_clock;

constexpr uint32_t kMmioBase = 0x7FC80000;
constexpr uint32_t kMmioMask = 0xFFFF0000;
constexpr uint32_t kMmioSize = 0x0000FFFF;
constexpr uint32_t kRegisterCount = 0x5003;  // RegisterFile::kRegisterCount

constexpr uint32_t kRegCpRbWptr = rex::graphics::XE_GPU_REG_CP_RB_WPTR;
constexpr uint32_t kRegRbEdramTiming = 0x0F00;
constexpr uint32_t kRegRbBcControl = 0x0F01;
constexpr uint32_t kRegD1ModeVCounter = 0x194C;
constexpr uint32_t kRegD1ModeVblankVlineStatus = 0x1951;
constexpr uint32_t kRegD1ModeViewportSize = 0x1961;

constexpr int kMaxIndirectDepth = 4;
// The real GPU waits as long as it takes; without one some conditions are never met, so the wait is cut
// short and the ring goes on.
constexpr auto kWaitRegMemMax = std::chrono::milliseconds(200);
constexpr uint16_t kMaxExtent = 2048 >> 3;  // xenos::kTexture2DCubeMaxWidthHeight >> 3
[[maybe_unused]] constexpr int32_t kUnusedReferenceSamples = 0;  // the SDK's query_occlusion_fake_sample_count
constexpr auto kReportEvery = std::chrono::seconds(10);

// Reads the ring (a power-of-two buffer of words that wraps) or an indirect buffer (linear).
struct Reader {
  const uint8_t* base = nullptr;
  uint32_t mask = 0;  // words - 1 in the ring; 0 in a linear buffer
  uint32_t pos = 0;
  uint32_t end = 0;

  uint32_t Pending() const { return mask ? ((end - pos) & mask) : (end - pos); }
  uint32_t Peek() const { return rex::memory::load_and_swap<uint32_t>(base + size_t(pos) * 4); }
  uint32_t Read() {
    const uint32_t value = Peek();
    Skip(1);
    return value;
  }
  void Skip(uint32_t words) { pos = mask ? ((pos + words) & mask) : (pos + words); }
};

bool Compare(uint32_t info, uint32_t value, uint32_t reference) {
  switch (info & 0x7) {
    case 0x0: return false;
    case 0x1: return value < reference;
    case 0x2: return value <= reference;
    case 0x3: return value == reference;
    case 0x4: return value != reference;
    case 0x5: return value >= reference;
    case 0x6: return value > reference;
    default: return true;
  }
}

// Register base of each SET_CONSTANT / LOAD_ALU_CONSTANT type, or UINT32_MAX.
uint32_t ConstantBase(uint32_t type_index) {
  switch ((type_index >> 16) & 0xFF) {
    case 0: return 0x4000;  // ALU
    case 1: return 0x4800;  // fetch
    case 2: return 0x4900;  // bool
    case 3: return 0x4908;  // loop
    case 4: return 0x2000;  // registers
    default: return UINT32_MAX;
  }
}

class RingGraphicsSystem final : public rex::system::IGraphicsSystem {
 public:
  RingGraphicsSystem() : registers_(kRegisterCount, 0) {}
  ~RingGraphicsSystem() override { Shutdown(); }

  X_STATUS SetupPresentation(rex::ui::WindowedAppContext* app_context) override {
#if UFC3_DEKO3D
    if (presenter_) {
      return X_STATUS_SUCCESS;
    }
    (void)app_context;
    if (!provider_) {
      provider_ = rex::deko3d::ProveedorDeko3d::Crear();  // a deko3d failure ends the process, logged
      if (!provider_) {
        REXLOG_ERROR("[gpu] could not create the deko3d device");
        return X_STATUS_UNSUCCESSFUL;
      }
    }
    presenter_ = provider_->CreatePresenter();
    if (!presenter_) {
      REXLOG_ERROR("[gpu] could not create the deko3d presenter");
      return X_STATUS_UNSUCCESSFUL;
    }
    REXLOG_INFO("[gpu] deko3d presenter up (the game's frames come with the renderer)");
#else
    (void)app_context;
#endif
    return X_STATUS_SUCCESS;
  }

  X_STATUS SetupGuestGpu(rex::runtime::FunctionDispatcher* dispatcher,
                         rex::system::KernelState* kernel_state) override {
    dispatcher_ = dispatcher;
    kernel_state_ = kernel_state;
    memory_ = dispatcher->memory();
    if (!mmio_registered_) {
      mmio_registered_ =
          memory_->AddVirtualMappedRange(kMmioBase, kMmioMask, kMmioSize, this, &ReadMmio, &WriteMmio);
      if (!mmio_registered_) {
        REXLOG_ERROR("[gpu] could not register the GPU's MMIO range");
        return X_STATUS_UNSUCCESSFUL;
      }
    }
    return X_STATUS_SUCCESS;
  }

  bool Activate() {
    if (active_.load()) return true;
    if (!memory_ || SetupPresentation(nullptr) != X_STATUS_SUCCESS) return false;
    REXCVAR_SET(host_present_from_non_ui_thread, false);
    surface_ = std::make_unique<rex::ui::ViNWindowSurface>(nwindowGetDefault());
    presenter_->SetWindowSurfaceFromUIThread(nullptr, surface_.get());
    REXCVAR_SET(nfsmw_nativo_pcf_barato, false);
    REXCVAR_SET(nfsmw_nativo_saltar_invisibles, true);
    REXCVAR_SET(nfsmw_nativo_sin_desenfoque, false);
    REXCVAR_SET(nfsmw_nativo_z_temprana, true);
    REXCVAR_SET(nfsmw_nativo_cielo_aplazado, false);
    REXCVAR_SET(nfsmw_nativo_sin_ps_sin_color, true);
    REXCVAR_SET(nfsmw_nativo_sombra_minimo, false);
    REXCVAR_SET(nfsmw_nativo_frontal_perezoso, false);
    REXCVAR_SET(nfsmw_dk_geometria_muestreo, false);
    REXCVAR_SET(nfsmw_dk_compilar_en_fondo, false);
    REXCVAR_SET(nfsmw_sombras_sin_vegetacion, false);
    REXCVAR_SET(nfsmw_nativo_ps_solo_alfa, false);
    REXCVAR_SET(nfsmw_nativo_sombras_sesgo_pendiente, 0);
    bool detail=false;
    const std::filesystem::path flag="sdmc:/switch/ufc3/gpu_profile.flag";
    std::error_code profile_error;
    if(std::filesystem::exists(flag,profile_error)){
      detail=std::filesystem::remove(flag,profile_error)&&!profile_error;
      if(detail){
        if(FILE* f=std::fopen("sdmc:/switch/ufc3/gpu_fight_0136.txt","wb")){
          std::fputs("UFC3 GPU detail0.136; max3 original combat frames; serialized draw timestamps distort this frame; not a production FPS benchmark\n",f);std::fclose(f);
        }
      }
    }
    REXCVAR_SET(nfsmw_dk_perfil_gpu_s,detail?20:0);
    REXLOG_INFO("[gpu-detail] enabled={} max3 frames; combat-like draws>=800;20s spacing; no replayed draws; gpu_fight_0136.txt",detail);
    REXCVAR_SET(deko_volcar_pasos, 0);
    REXLOG_INFO("[performance] profile=performance audience=instanced-off early-depth=on no-color-PS=off exact-shader-state=on");
    ufc3::gpu::capture::enabled = REXCVAR_GET(deko_volcar_pasos)>0;
    REXLOG_INFO("[render-capture] enabled intermediate frames: {}",REXCVAR_GET(deko_volcar_pasos));
    if (!ufc3::shaders::Global().Cargar("sdmc:/switch/ufc3/ufc3_shaders.dslib")) return false;
    REXLOG_INFO("[gpu] warming the real renderer before title workers start");
    if (!EnsureRenderer()) return false;
    if (!VerifyCompilerUnderLoad()) return false;
    REXLOG_INFO("[gpu] renderer resources and internal shaders ready before title resume");
    async_present_ = !std::filesystem::exists("sdmc:/switch/ufc3/async_render_off.flag");
    REXLOG_INFO("[async-render] {}: PM4 producer / main-thread display consumer; event wake; guest video remains 60Hz; no simulation-rate override", async_present_?"ON":"legacy fallback");
    active_.store(true);
    last_report_ = Clock::now();
    vblank_thread_ = rex::system::object_ref<rex::system::XHostThread>(new rex::system::XHostThread(
        kernel_state_, 128 * 1024, 0, [this]() { return VblankLoop(); }));
    vblank_thread_->set_name("GPU vblank");
    if (vblank_thread_->Create() != X_STATUS_SUCCESS) {
      active_.store(false); vblank_thread_.reset(); return false;
    }
    ring_thread_ = rex::system::object_ref<rex::system::XHostThread>(new rex::system::XHostThread(
        kernel_state_, 128 * 1024, 0, [this]() { return RingLoop(); }));
    ring_thread_->set_name("GPU ring");
    if (ring_thread_->Create() != X_STATUS_SUCCESS) {
      ring_thread_.reset(); Shutdown(); return false;
    }
    REXLOG_INFO("[gpu] ring reader started; native display attached");
    return VerifyRing();
  }

  bool VerifyRing() {
    // Drive the real worker via its registered MMIO handler. The completion
    // marker is read only after the worker publishes its read-pointer update.
    probe_buffer_ = memory_->SystemHeapAlloc(4096, 4096, rex::memory::kSystemHeapPhysical);
    if (!probe_buffer_) return false;
    auto* words = memory_->TranslateVirtual<rex::be<uint32_t>*>(probe_buffer_);
    std::memset(words, 0, 4096);
    const uint32_t physical = memory_->GetPhysicalAddress(probe_buffer_);
    for (size_t i = 0; i < detail::kMeInitPacket.size(); ++i) words[i] = detail::kMeInitPacket[i];
    uint32_t end=19;
    for (uint32_t id=0;id<ufc3::shaders::bootstrap::kPrograms.size();++id) {
      const auto& shader=ufc3::shaders::bootstrap::kPrograms[id];
      words[end++]=xenos::MakePacketType3(xenos::PM4_IM_LOAD_IMMEDIATE,uint32_t(shader.words.size()+2));
      words[end++]=shader.vertex ? 0 : 1;
      words[end++]=uint32_t(shader.words.size());
      for (auto word:shader.words) words[end++]=word;
    }
    words[end++]=xenos::MakePacketType3(xenos::PM4_MEM_WRITE,2);
    words[end++]=(physical+2048)|2;
    words[end++]=0x13579BDF;
    words[512] = 0;
    words[513] = 0xFFFFFFFF;
    InitializeRingBuffer(physical, 7);  // 256 words; all six programs; sequence uses 151
    EnableReadPointerWriteBack(physical + 2052, 0);
    auto* handler = rex::runtime::MMIOHandler::global_handler();
    uint32_t readback = 0;
    if (!handler || !handler->CheckStore(kMmioBase + kRegCpRbWptr * 4, end) ||
        !handler->CheckLoad(kMmioBase + kRegCpRbWptr * 4, &readback) || readback != end) return false;
    const auto deadline = Clock::now() + std::chrono::seconds(3);
    while (uint32_t(words[513]) != end && Clock::now() < deadline)
      rex::thread::Sleep(std::chrono::milliseconds(1));
    const bool okay = uint32_t(words[513]) == end && bootstrap_stage_bits_.load(std::memory_order_acquire)==63 && me_init_seen_.load(std::memory_order_acquire) && uint32_t(words[512]) == 0x13579BDF;
    read_pointer_writeback_.store(0);
    ring_base_.store(0); ring_words_.store(0); write_pointer_.store(0);
    ring_generation_.fetch_add(1);
    REXLOG_INFO("Native GPU MMIO / real ring worker / checked ME_INIT / exact XEX/captured VS-PS (6 programs) / PM4 MEM_WRITE / read-pointer writeback: {}", okay ? "PASS" : "FAIL");
    return okay;
  }
  bool EnginesReady() const { return active_.load() && provider_ && presenter_; }
  void Paint() {
    if (!presenter_) return;
    if (async_present_) {
      const auto ready=frame_ready_.Wait();
      if (ready == FrameReady::Result::Stopped) return;
      const uint64_t now=uint64_t(std::chrono::duration_cast<std::chrono::nanoseconds>(Clock::now().time_since_epoch()).count());
      if(!idle_paint_.Allow(ready==FrameReady::Result::Ready,now))return;
    } else {
      rex::thread::Sleep(std::chrono::milliseconds(10));
    }
    presenter_->PaintFromUIThread(false);
  }
  bool has_presentation() const override { return presenter_ != nullptr; }
  rex::ui::GraphicsProvider* provider() const override { return provider_.get(); }
  rex::ui::Presenter* presenter() const override { return presenter_.get(); }

  void SetInterruptCallback(uint32_t callback, uint32_t user_data) override {
    callback_data_.store(user_data, std::memory_order_release);
    callback_.store(callback, std::memory_order_release);
    REXLOG_INFO("[gpu] interrupt callback {:08X} ({:08X})", callback, user_data);
  }

  void InitializeRingBuffer(uint32_t ptr, uint32_t size_log2) override {
    // As in CommandProcessor::InitializeRingBuffer: (1 << (size_log2 + 3)) bytes.
    write_pointer_.store(0, std::memory_order_release);
    me_init_seen_.store(false, std::memory_order_release);
    bootstrap_stage_bits_.store(0, std::memory_order_release);
    registers_[kRegCpRbWptr] = 0;
    ring_words_.store(uint32_t(1) << (size_log2 + 1), std::memory_order_release);
    ring_base_.store(ptr, std::memory_order_release);
    ring_generation_.fetch_add(1, std::memory_order_acq_rel);
    REXLOG_INFO("[gpu] ring at {:08X}, {} words", ptr, uint32_t(1) << (size_log2 + 1));
  }

  void EnableReadPointerWriteBack(uint32_t ptr, uint32_t block_size_log2) override {
    (void)block_size_log2;
    read_pointer_writeback_.store(ptr, std::memory_order_release);
  }

  void Shutdown() override {
    if (!active_.exchange(false)) {
      DestroyPresentation();
      return;
    }
    {
      std::lock_guard<std::mutex> lock(ring_mutex_);
    }
    ring_cv_.notify_all();
    frame_ready_.Stop();
    if (ring_thread_) {
      ring_thread_->Wait(0, 0, 0, nullptr);
      ring_thread_.reset();
    }
    if (vblank_thread_) {
      vblank_thread_->Wait(0, 0, 0, nullptr);
      vblank_thread_.reset();
    }
    DestroyPresentation();
  }

  // After the threads: the presenter goes before its provider, on the UI thread.
  void DestroyPresentation() {
    destinos_.reset();  // frees its deko3d memory before the device goes
    if (presenter_) {
      presenter_->SetWindowSurfaceFromUIThread(nullptr, nullptr);
      presenter_.reset();
    }
    provider_.reset();
  }

 private:
  // --- MMIO registers ---------------------------------------------------------

  static uint32_t ReadMmio(void* ppc_context, void* context, uint32_t address) {
    (void)ppc_context;
    return static_cast<RingGraphicsSystem*>(context)->ReadMmioRegister(address);
  }

  static void WriteMmio(void* ppc_context, void* context, uint32_t address, uint32_t value) {
    (void)ppc_context;
    static_cast<RingGraphicsSystem*>(context)->WriteMmioRegister(address, value);
  }

  // The same fixed values as the SDK's emulation (graphics/graphics_system.cpp).
  uint32_t ReadMmioRegister(uint32_t address) {
    const uint32_t r = (address & 0xFFFF) / 4;
    switch (r) {
      case kRegRbEdramTiming:
        return 0x08100748;
      case kRegRbBcControl:
        return 0x0000200E;
      case kRegD1ModeVCounter: {
        rex::system::X_VIDEO_MODE mode;
        rex::kernel::xboxkrnl::VdQueryVideoMode(&mode);
        return std::min(uint32_t(mode.display_height), uint32_t(0x0FFF));
      }
      case kRegD1ModeVblankVlineStatus:
        return 1;  // in vblank
      case kRegD1ModeViewportSize: {
        rex::system::X_VIDEO_MODE mode;
        rex::kernel::xboxkrnl::VdQueryVideoMode(&mode);
        const uint32_t width = std::min(uint32_t(mode.display_width), uint32_t(0x0FFF));
        const uint32_t height = std::min(uint32_t(mode.display_height), uint32_t(0x0FFF));
        return (width << 16) | height;
      }
      default:
        return Register(r);
    }
  }

  void WriteMmioRegister(uint32_t address, uint32_t value) {
    const uint32_t r = (address & 0xFFFF) / 4;
    if (r < kRegisterCount) {
      registers_[r] = value;  // no side effects through MMIO (graphics_system.cpp)
    }
    if (r == kRegCpRbWptr) {
      write_pointer_.store(value, std::memory_order_release);
      // Taking the lock for an instant avoids losing the wakeup if the ring thread is between checking
      // and going to sleep.
      {
        std::lock_guard<std::mutex> lock(ring_mutex_);
      }
      ring_cv_.notify_one();
    }
  }

  uint32_t Register(uint32_t index) const { return index < kRegisterCount ? registers_[index] : 0; }

  bool WriteConstantBlock(Reader& input,uint32_t index,uint32_t count){
#if UFC3_DEKO3D
    if(!ufc3::gpu::pm4::Range(index,count))return false;
    if(ufc3::gpu::pm4::Write(input,registers_.data(),generacion_constantes_vs_,generacion_constantes_ps_,generacion_fetch_,index,count)){
      pm4_constant_words_+=count;++pm4_constant_blocks_;return true;
    }
#endif
    return false;
  }
  uint64_t pm4_constant_words_=0,pm4_constant_blocks_=0;

  // Register writes from the ring, with the side effects the game relies on.
  void WriteRegister(uint32_t index, uint32_t value) {
    if (index >= kRegisterCount) {
      return;
    }
    if (index == rex::graphics::XE_GPU_REG_COHER_STATUS_HOST) {
      value |= UINT32_C(0x80000000);
    }
#if UFC3_DEKO3D
    // What the renderer caches per generation (PeticionDibujo): bumped only when a value really changes.
    if (registers_[index] != value) {
      if (index >= 0x4000 && index < 0x4800) {
        ++(index < 0x4400 ? generacion_constantes_vs_ : generacion_constantes_ps_);
      } else if (index >= 0x4800 && index <= 0x48BF) {
        ++generacion_fetch_;
      } else if (EsRegistroDeEncuadre(index)) {
        ++generacion_encuadre_;
      }
    }
#endif
    registers_[index] = value;
    // Scratch registers are mirrored to memory (SCRATCH_ADDR) for the ones SCRATCH_UMSK selects: the game
    // waits on those values to know where the GPU is.
    if (index >= rex::graphics::XE_GPU_REG_SCRATCH_REG0 && index <= rex::graphics::XE_GPU_REG_SCRATCH_REG7) {
      const uint32_t n = index - rex::graphics::XE_GPU_REG_SCRATCH_REG0;
      if ((UINT32_C(1) << n) & registers_[rex::graphics::XE_GPU_REG_SCRATCH_UMSK]) {
        const uint32_t address = registers_[rex::graphics::XE_GPU_REG_SCRATCH_ADDR] + n * 4;
        rex::memory::store_and_swap<uint32_t>(memory_->TranslatePhysical(address), value);
        GuestSeesGpuProgress();
      }
    }
  }

  // The guest can see the GPU move on (a fence value written to memory, a scratch register mirrored, an interrupt):
  // from there it may rewrite vertex and index memory the GPU already drew from. Dead Space 2 refills one dynamic
  // vertex buffer for its translucent draws this way, several times a frame at the same address. The renderer keeps
  // copies of ranges it already uploaded (in the work slot, and per epoch in the geometry store) and forgets them
  // when this counter moves; without it every translucent batch after the first was drawn with the first one's
  // vertices: the huge triangles across the screen.
  static void GuestSeesGpuProgress() {
#if UFC3_DEKO3D
    rex::x360::g_sincronizaciones_anillo.fetch_add(1, std::memory_order_relaxed);
#endif
  }

  // --- GPU memory (the two low bits of the address are the byte order) --------

  uint32_t ReadMemory(uint32_t address) const {
    uint32_t value;
    std::memcpy(&value, memory_->TranslatePhysical(address & ~uint32_t(0x3)), sizeof(value));
    return xenos::GpuSwap(value, static_cast<xenos::Endian>(address & 0x3));
  }

  void WriteMemory(uint32_t address, uint32_t value) {
    GuestSeesGpuProgress();
    const uint32_t swapped = xenos::GpuSwap(value, static_cast<xenos::Endian>(address & 0x3));
    std::memcpy(memory_->TranslatePhysical(address & ~uint32_t(0x3)), &swapped, sizeof(swapped));
  }

  // --- Threads ----------------------------------------------------------------

  // Creates the deko renderer backend on first use (on the ring thread, as the device allows). The game plugs in no
  // effects, so it uses the default hooks.
  #include "render_service_checks.inc"

  bool EnsureRenderer() {
    if (destinos_) {
      return true;
    }
    if (!provider_ || !presenter_) {
      return false;
    }
    destinos_ = rex::x360::CrearDestinosDeko3d(
        static_cast<rex::deko3d::ProveedorDeko3d*>(provider_.get()), memory_);
    if (destinos_) {
      REXLOG_INFO("[gpu] deko3d renderer backend up (minimal renderer: draws, resolves and the Swap's frontbuffer)");
    }
    return destinos_ != nullptr;
  }

  // Runs the game's interrupt callback on the calling thread (one of ours, an XHostThread).
  void Interrupt(uint32_t source, uint32_t cpu) {
    const uint32_t callback = callback_.load(std::memory_order_acquire);
    if (!callback || !dispatcher_) {
      return;
    }
    auto* thread = rex::system::XThread::GetCurrentThread();
    if (!thread) {
      return;
    }
    thread->SetActiveCpu(uint8_t(cpu));
    uint64_t args[] = {source, callback_data_.load(std::memory_order_acquire)};
    dispatcher_->ExecuteInterrupt(thread->thread_state(), callback, args, 2);
  }

  int VblankLoop() {
    rex::system::X_VIDEO_MODE mode;
    rex::kernel::xboxkrnl::VdQueryVideoMode(&mode);
    const double hz = std::max(1.0, double(float(mode.refresh_rate)));
    const auto interval =
        std::chrono::duration_cast<Clock::duration>(std::chrono::duration<double>(1.0 / hz));
    auto next = Clock::now() + interval;
    while (active_.load(std::memory_order_acquire)) {
      const auto now = Clock::now();
      // After a long pause (loading, a debugger) the missed vblanks are not replayed.
      if (now - next > std::chrono::milliseconds(250)) {
        next = now;
      }
      while (now >= next) {
        counter_.fetch_add(1, std::memory_order_relaxed);
        vblanks_.fetch_add(1, std::memory_order_relaxed);
        Interrupt(0, 2);
        next += interval;
      }
      const auto remaining=next-Clock::now();
      if(remaining>Clock::duration::zero())
        rex::thread::Sleep(std::chrono::ceil<std::chrono::microseconds>(remaining));
    }
    return 0;
  }

  int RingLoop() {
    uint32_t read = 0;
    uint32_t generation = 0;
    while (active_.load(std::memory_order_acquire)) {
      {
        std::unique_lock<std::mutex> lock(ring_mutex_);
        ring_cv_.wait_for(lock, std::chrono::milliseconds(4), [&] {
          return !active_.load(std::memory_order_acquire) ||
                 write_pointer_.load(std::memory_order_acquire) != read ||
                 ring_generation_.load(std::memory_order_acquire) != generation;
        });
      }
      if (!active_.load(std::memory_order_acquire)) {
        break;
      }
      Report();
      const uint32_t gen = ring_generation_.load(std::memory_order_acquire);
      if (gen != generation) {
        generation = gen;
        read = 0;  // InitializeRingBuffer leaves the read pointer at zero
#if UFC3_DEKO3D
        // Test shaders must never carry into the title's newly bound ring.
        vs_=nullptr; ps_=nullptr; vs_microcode_.clear(); vs_physical_=0;
#endif
      }
      const uint32_t base = ring_base_.load(std::memory_order_acquire);
      const uint32_t words = ring_words_.load(std::memory_order_acquire);
      if (!base || !words) {
        continue;
      }
      const uint32_t written = write_pointer_.load(std::memory_order_acquire) & (words - 1);
      if (written == read) {
        continue;
      }
      Reader reader;
      reader.base = memory_->TranslatePhysical(base);
      reader.mask = words - 1;
      reader.pos = read;
      reader.end = written;
      while (reader.Pending()) {
        if (!Packet(reader, 0)) {
          break;  // partial packet: the rest comes with the next CP_RB_WPTR
        }
      }
      read = reader.pos;
#if UFC3_DEKO3D
      if (destinos_) {
        destinos_->EsperarSubidas();
      }
#endif
      const uint32_t writeback = read_pointer_writeback_.load(std::memory_order_acquire);
      if (writeback) {
        rex::memory::store_and_swap<uint32_t>(memory_->TranslatePhysical(writeback), read);
        // Not a GuestSeesGpuProgress: it is written after every batch of the ring, and each one made the renderer's
        // geometry store check every range again (an epoch). Ring memory comes back only after a wrap, frames later.
      }
    }
    return 0;
  }

  // One line every kReportEvery, on the ring thread, so the log shows whether the game is advancing.
  void Report() {
    const auto now = Clock::now();
    if (now - last_report_ < kReportEvery) {
      return;
    }
    // Original engine timing block:82748C20 sets it,82748D38 halves it,
    //82748DC8 restores it. Diagnostic only; these values are not tick counts.
    const uint8_t* timing=memory_->TranslateVirtual<const uint8_t*>(0x833C80B8u);
    auto timing_float=[&](unsigned offset){const uint32_t bits=rex::memory::load_and_swap<uint32_t>(timing+offset);float v;std::memcpy(&v,&bits,4);return v;};
    REXLOG_INFO("[engine-timing] target-Hz={} nominal-frame-ms={:.3f} step-scale={:.3f} inverse-scale={:.3f}; original block, not measured simulation rate",
      rex::memory::load_and_swap<uint32_t>(timing+8),timing_float(32),timing_float(56),timing_float(60));
    const auto power_stats=idle_paint_.TakeStats();
    REXLOG_INFO("[display-power] fresh={} idle-recovery={} duplicate-paints-skipped={}; wait timeout20ms; fresh frames never skipped",power_stats.fresh,power_stats.idle,power_stats.skipped);
    const auto async_stats = frame_ready_.TakeStats();
    REXLOG_INFO("[async-render] published={} display-wakes={} mean-wake-us={:.1f}; mailbox may coalesce pictures; swaps are not simulation ticks", async_stats.published,async_stats.consumed,async_stats.consumed?double(async_stats.wake_ns)/async_stats.consumed/1000.0:0.0);
    const double seconds = std::chrono::duration<double>(now - last_report_).count();
    last_report_ = now;
    REXLOG_INFO("[gpu] {:.1f} s: {} swaps ({:.1f}/s), {} draws, {} packets, {} vblanks, {} waits cut short",
                seconds, swaps_ - reported_swaps_, double(swaps_ - reported_swaps_) / seconds,
                draws_ - reported_draws_, packets_ - reported_packets_,
                vblanks_.load(std::memory_order_relaxed), waits_cut_short_);
    reported_swaps_ = swaps_;
    reported_draws_ = draws_;
    reported_packets_ = packets_;
    REXLOG_INFO("[gpu] ring waits: {} WAIT_REG_MEM waited {:.1f} ms in total", reg_mem_waits_,
                double(reg_mem_wait_ns_) / 1e6);
    reg_mem_waits_ = 0;
    reg_mem_wait_ns_ = 0;
#if UFC3_DEKO3D
    Ufc3ReportCpuBulk();
    Ufc3ReportFenceWait();
    REXLOG_INFO("[pm4-constants] exact bulk words={} blocks={} VS/PS/fetch generations preserved; side-effect registers use original path",pm4_constant_words_,pm4_constant_blocks_);
    pm4_constant_words_=pm4_constant_blocks_=0;
    REXLOG_INFO("[shader-identification] exact cache hits={} (bounded256; full word and stage comparison)",identification_cache_hits_);
    identification_cache_hits_=0;
    REXLOG_INFO("[shader-reload] interval exact repeats skipped VS={} PS={}; identification calls={} CPU-ms={:.2f}",shader_reload_vs_skipped_,shader_reload_ps_skipped_,shader_reload_identified_,double(shader_reload_ns_)/1e6);
    shader_reload_vs_skipped_=shader_reload_ps_skipped_=shader_reload_identified_=shader_reload_ns_=0;
    const ufc3::shaders::Estadisticas s = ufc3::shaders::Global().estadisticas();
    REXLOG_INFO("[gpu] shaders: {} loads (address {}, address refused {}, learned {}, microcode {}, similar {}, "
                "unknown {}); objects {} ({} not in the library, {} without a microcode address)",
                s.cargas, s.por_direccion, s.direccion_rechazada, s.por_aprendizaje, s.por_microcodigo,
                s.por_parecido, s.desconocidas,
                s.objetos, s.objetos_sin_entrada, s.objetos_sin_direccion);
    // What the draws sent to the renderer target and draw (ColorRenderTargetFormat of each written color
    // target, DepthRenderTargetFormat when depth is on, primitive type): the formats it does not handle yet show
    // up here with how many draws they cost.
    std::string formats;
    for (uint32_t f = 0; f < 16; ++f) {
      if (color_formats_[f]) formats += fmt::format(" c{}:{}", f, color_formats_[f]);
    }
    for (uint32_t f = 0; f < 2; ++f) {
      if (depth_formats_[f]) formats += fmt::format(" z{}:{}", f, depth_formats_[f]);
    }
    std::string primitives;
    for (uint32_t t = 0; t < 32; ++t) {
      if (primitive_types_[t]) primitives += fmt::format(" {}:{}", t, primitive_types_[t]);
    }
    std::string orders;
    static constexpr const char* kOrder[4] = {"none", "8in16", "8in32", "16in32"};
    for (uint32_t k = 0; k < 8; ++k) {
      if (index_orders_[k]) orders += fmt::format(" {}-bit {}:{}", k < 4 ? 16 : 32, kOrder[k & 3], index_orders_[k]);
    }
    index_orders_ = {};
#if UFC3_DEKO3D
    const uint32_t syncs = rex::x360::g_sincronizaciones_anillo.load(std::memory_order_relaxed);
    const uint32_t syncs_interval = syncs - syncs_reported_;
    syncs_reported_ = syncs;
#else
    const uint32_t syncs_interval = 0;
#endif
    REXLOG_INFO("[gpu] draw targets:{}; primitive types:{}; indices:{}; {} emulated clears, {} multisampled draws drawn "
                "at 1x; {} guest-visible GPU progress points (renderer copies forgotten)", formats, primitives, orders,
                clears_, msaa_draws_, syncs_interval);
    color_formats_ = {};
    depth_formats_ = {};
    primitive_types_ = {};
    uint64_t dibujados = 0, rechazados = 0;
    if (destinos_) {
      const rex::x360::EstadisticasDibujos e = destinos_->EstadisticasDeDibujos();
      dibujados = e.dibujados;
      rechazados = e.rechazados;
    }
    REXLOG_INFO("[gpu] draws: {} geometry, {} sent to the renderer: {} drawn, {} rejected by it; skipped here: "
                "{} without VS, {} without PS (the renderer logs each rejection cause once)",
                geometria_, enviados_, dibujados, rechazados, sin_vs_, sin_ps_);
#endif
  }

  // --- PM4 packets ------------------------------------------------------------

  // Consumes a whole packet, or leaves the position untouched if it is not complete yet.
  bool Packet(Reader& reader, int depth) {
    const uint32_t packet = reader.Peek();
    uint32_t count = 0;
    switch (packet >> 30) {
      case 0: count = packet ? ((packet >> 16) & 0x3FFF) + 1 : 0; break;
      case 1: count = 2; break;
      case 2: count = 0; break;
      default: count = ((packet >> 16) & 0x3FFF) + 1; break;
    }
    if (reader.Pending() < count + 1) {
      return false;
    }
    reader.Skip(1);
    ++packets_;
    Reader data = reader;
    reader.Skip(count);
    if (!packet) {
      return true;
    }
    switch (packet >> 30) {
      case 0: {
        const uint32_t index = packet & 0x7FFF;
        const bool one_register = (packet >> 15) & 0x1;
        if(!one_register && WriteConstantBlock(data,index,count))break;
        for (uint32_t i = 0; i < count; ++i) {
          WriteRegister(one_register ? index : index + i, data.Read());
        }
        break;
      }
      case 1: {
        const uint32_t value1 = data.Read();
        const uint32_t value2 = data.Read();
        WriteRegister(packet & 0x7FF, value1);
        WriteRegister((packet >> 11) & 0x7FF, value2);
        break;
      }
      case 2:
        break;
      default:
        PacketType3(data, packet, count, depth);
        break;
    }
    return true;
  }

  void PacketType3(Reader& data, uint32_t packet, uint32_t count, int depth) {
    const uint32_t opcode = (packet >> 8) & 0x7F;
    if ((packet & 0x1) && (!(bin_select_ & bin_mask_) || opcode == xenos::PM4_XE_SWAP)) {
      return;  // predicate fails; predicated Swaps are always dropped
    }
    switch (opcode) {
      case xenos::PM4_ME_INIT: {
        std::array<uint32_t, 19> initialization{};
        initialization[0] = packet;
        if (count != 18) {
          REXLOG_ERROR("[gpu] unsupported ME_INIT payload size {}", count);
          rex::FlushLogging(); svcExitProcess();
        }
        for (uint32_t i = 0; i < count; ++i) initialization[i + 1] = data.Read();
        if (!detail::MatchesMeInit(initialization)) {
          REXLOG_ERROR("[gpu] unsupported ME_INIT configuration; no firmware initialization claimed");
          rex::FlushLogging(); svcExitProcess();
        }
        me_initialization_ = initialization;
        me_init_seen_.store(true, std::memory_order_release);
        REXLOG_INFO("[gpu] native command processor accepted checked ME_INIT (19 words)");
        break;
      }
      case xenos::PM4_INTERRUPT: {
        if (count < 1) break;
        const uint32_t cpus = data.Read();
        GuestSeesGpuProgress();
        for (uint32_t cpu = 0; cpu < 6; ++cpu) {
          if (cpus & (1u << cpu)) {
            Interrupt(1, cpu);
          }
        }
        break;
      }
      case xenos::PM4_XE_SWAP:
        // VdSwap writes "SWAP", the frontbuffer's physical address and its size. The renderer presents whatever is
        // resolved (clears and, once the ring decoder feeds draws, the frame). Handheld 1280x720.
        ++swaps_;
        counter_.fetch_add(1, std::memory_order_relaxed);
        if (EnsureRenderer()) {
          // VdSwap describes the frontbuffer in fetch constant 0; an empty TexturaSwap finds nothing (black).
          const auto swap=rex::x360::LeerTexturaSwap(registers_.data());
          const uint32_t visible_w=(swap.dword[2]&0x1FFFu)+1u;
          const uint32_t visible_h=((swap.dword[2]>>13)&0x1FFFu)+1u;
          const bool published=destinos_->Presentar(presenter_.get(),swap,visible_w,visible_h);
          if (published && async_present_) frame_ready_.Publish();
          if (swaps_<=8) REXLOG_INFO("[gpu] title SWAP #{}: guest frontbuffer published={}",swaps_,published);
        }
        break;
      case xenos::PM4_INDIRECT_BUFFER:
      case xenos::PM4_INDIRECT_BUFFER_PFD: {
        if (count < 2) break;
        const uint32_t address = data.Read() & 0x1FFFFFFF;
        const uint32_t length = data.Read() & 0xFFFFF;
        if (depth < kMaxIndirectDepth) {
          Reader indirect;
          indirect.base = memory_->TranslatePhysical(address);
          indirect.end = length;
          while (indirect.Pending() && Packet(indirect, depth + 1)) {
          }
        }
        break;
      }
      case xenos::PM4_WAIT_REG_MEM: {
        if (count < 5) break;
        const uint32_t info = data.Read();
        const uint32_t poll = data.Read();
        const uint32_t reference = data.Read();
        const uint32_t mask = data.Read();
        const auto start = Clock::now();
        const auto limit = start + kWaitRegMemMax;
        bool waited = false;
        uint64_t measured_sleep_ns=0;uint32_t measured_polls=0,measured_sleeps=0;
        for (;;) {
          ++measured_polls;
          if (!(info & 0x10) && poll == rex::graphics::XE_GPU_REG_COHER_STATUS_HOST &&
              (Register(poll) & UINT32_C(0x80000000))) {
            registers_[poll] = 0;  // MakeCoherent: there is no GPU cache to flush
          }
          const uint32_t value = (info & 0x10) ? ReadMemory(poll) : Register(poll);
          if (Compare(info, value & mask, reference)) {
            break;
          }
          if (Clock::now() >= limit || !active_.load(std::memory_order_acquire)) {
            if (waits_cut_short_++ == 0) {
              REXLOG_WARN("[gpu] WAIT_REG_MEM not met ({} {:08X} ref {:08X} mask {:08X}), stopping",
                          (info & 0x10) ? "memory" : "register", poll, reference, mask);
            }
            rex::FlushLogging(); svcExitProcess();
          }
          waited = true;
          // A single short initial sleep replaces rapid scheduler-yield calls.
          // Later probes retain the bounded interval and original predicate.
          const auto sleep_started=Clock::now();
          rex::thread::Sleep(std::chrono::microseconds(measured_sleeps?250:50));
          measured_sleep_ns+=uint64_t(std::chrono::duration_cast<std::chrono::nanoseconds>(Clock::now()-sleep_started).count());
          ++measured_sleeps;
        }
        if (waited) {
          ++reg_mem_waits_;
          if(reg_mem_waits_<=8||(reg_mem_waits_%120)==0)REXLOG_INFO(
            "[gpu-wait] info={:08X} poll={:08X} ref={:08X} mask={:08X} elapsed-ms={:.3f} sleeps={} actual-sleep-ms={:.3f} polls={}; predicate and timeout unchanged; initial sleep 50us; sleep poll 250us; no yield polling",
            info,poll,reference,mask,double(std::chrono::duration_cast<std::chrono::nanoseconds>(Clock::now()-start).count())/1e6,
            measured_sleeps,double(measured_sleep_ns)/1e6,measured_polls);
          reg_mem_wait_ns_ += uint64_t(std::chrono::duration_cast<std::chrono::nanoseconds>(Clock::now() - start).count());
        }
        break;
      }
      case xenos::PM4_REG_RMW: {
        if (count < 3) break;
        const uint32_t info = data.Read();
        const uint32_t and_value = data.Read();
        const uint32_t or_value = data.Read();
        uint32_t value = Register(info & 0x1FFF);
        value &= ((info >> 31) & 0x1) ? Register(and_value & 0x1FFF) : and_value;
        value |= ((info >> 30) & 0x1) ? Register(or_value & 0x1FFF) : or_value;
        WriteRegister(info & 0x1FFF, value);
        break;
      }
      case xenos::PM4_REG_TO_MEM: {
        if (count < 2) break;
        const uint32_t reg = data.Read();
        const uint32_t address = data.Read();
        WriteMemory(address, Register(reg));
        break;
      }
      case xenos::PM4_MEM_WRITE: {
        if (count < 1) break;
        uint32_t address = data.Read();
        for (uint32_t i = 1; i < count; ++i) {
          WriteMemory(address, data.Read());
          address += 4;
        }
        break;
      }
      case xenos::PM4_COND_WRITE: {
        if (count < 6) break;
        const uint32_t info = data.Read();
        const uint32_t poll = data.Read();
        const uint32_t reference = data.Read();
        const uint32_t mask = data.Read();
        const uint32_t target = data.Read();
        const uint32_t value_to_write = data.Read();
        const uint32_t value = (info & 0x10) ? ReadMemory(poll) : Register(poll);
        if (Compare(info, value & mask, reference)) {
          if (info & 0x100) {
            WriteMemory(target, value_to_write);
          } else {
            WriteRegister(target, value_to_write);
          }
        }
        break;
      }
      case xenos::PM4_EVENT_WRITE:
        if (count < 1) break;
        WriteRegister(rex::graphics::XE_GPU_REG_VGT_EVENT_INITIATOR, data.Read() & 0x3F);
        break;
      case xenos::PM4_EVENT_WRITE_SHD: {
        if (count < 3) break;
        const uint32_t initiator = data.Read();
        const uint32_t address = data.Read();
        const uint32_t value = data.Read();
        WriteRegister(rex::graphics::XE_GPU_REG_VGT_EVENT_INITIATOR, initiator & 0x3F);
        WriteMemory(address, ((initiator >> 31) & 0x1) ? counter_.load(std::memory_order_relaxed) : value);
        break;
      }
      case xenos::PM4_EVENT_WRITE_EXT: {
        if (count < 2) break;
        const uint32_t initiator = data.Read();
        const uint32_t address = data.Read();
        WriteRegister(rex::graphics::XE_GPU_REG_VGT_EVENT_INITIATOR, initiator & 0x3F);
        // Screen extent of the previous draw: the maximum, as the SDK does.
        const uint16_t extent[] = {0, kMaxExtent, 0, kMaxExtent, 0, 1};
        uint8_t* target = memory_->TranslatePhysical(address & ~uint32_t(0x3));
        for (size_t i = 0; i < std::size(extent); ++i) {
          rex::memory::store_and_swap<uint16_t>(target + i * 2, extent[i]);
        }
        break;
      }
      case xenos::PM4_EVENT_WRITE_ZPD: {
        if (count < 1) break;
        WriteRegister(rex::graphics::XE_GPU_REG_VGT_EVENT_INITIATOR, data.Read() & 0x3F);
        OcclusionQuery(Register(rex::graphics::XE_GPU_REG_RB_SAMPLE_COUNT_ADDR));
        break;
      }
      case xenos::PM4_SET_CONSTANT: {
        if (count < 1) break;
        const uint32_t type_index = data.Read();
        const uint32_t base = ConstantBase(type_index);
        if (base != UINT32_MAX) {
          const uint32_t index = base + (type_index & 0x7FF);
          if(WriteConstantBlock(data,index,count-1))break;
          for (uint32_t i = 1; i < count; ++i) {
            WriteRegister(index + i - 1, data.Read());
          }
        }
        break;
      }
      case xenos::PM4_SET_CONSTANT2:
      case xenos::PM4_SET_SHADER_CONSTANTS: {
        // First word: the register index; the rest is written consecutively.
        if (count < 1) break;
        const uint32_t index = data.Read() & 0xFFFF;
        if(WriteConstantBlock(data,index,count-1))break;
        for (uint32_t i = 1; i < count; ++i) {
          WriteRegister(index + i - 1, data.Read());
        }
        break;
      }
      case xenos::PM4_LOAD_ALU_CONSTANT: {
        // Registers loaded from guest memory instead of from the ring.
        if (count < 3) break;
        const uint32_t address = data.Read() & 0x3FFFFFFF;
        const uint32_t type_index = data.Read();
        const uint32_t n = data.Read() & 0xFFF;
        const uint32_t base = ConstantBase(type_index);
        if (base != UINT32_MAX) {
          const uint8_t* source = memory_->TranslatePhysical(address);
          const uint32_t index = base + (type_index & 0x7FF);
          Reader constants;constants.base=source;constants.end=n;
          if(WriteConstantBlock(constants,index,n))break;
          for (uint32_t i = 0; i < n; ++i) {
            WriteRegister(index + i, rex::memory::load_and_swap<uint32_t>(source + size_t(i) * 4));
          }
        }
        break;
      }
      case xenos::PM4_VIZ_QUERY: {
        // When a query ends it is reported as visible, in case the game reads the result (as the SDK does).
        if (count < 1) break;
        const uint32_t word = data.Read();
        const uint32_t id = word & 0x3F;
        if (!(word & 0x100)) {
          WriteRegister(rex::graphics::XE_GPU_REG_VGT_EVENT_INITIATOR, xenos::VIZQUERY_START);
        } else {
          WriteRegister(rex::graphics::XE_GPU_REG_VGT_EVENT_INITIATOR, xenos::VIZQUERY_END);
          const uint32_t reg = id < 32 ? uint32_t(rex::graphics::XE_GPU_REG_PA_SC_VIZ_QUERY_STATUS_0)
                                       : uint32_t(rex::graphics::XE_GPU_REG_PA_SC_VIZ_QUERY_STATUS_1);
          registers_[reg] |= UINT32_C(1) << (id < 32 ? id : id - 32);
        }
        break;
      }
      case xenos::PM4_SET_BIN_MASK_LO:
        if (count < 1) break;
        bin_mask_ = (bin_mask_ & 0xFFFFFFFF00000000ull) | data.Read();
        break;
      case xenos::PM4_SET_BIN_MASK_HI:
        if (count < 1) break;
        bin_mask_ = (bin_mask_ & 0xFFFFFFFFull) | (uint64_t(data.Read()) << 32);
        break;
      case xenos::PM4_SET_BIN_SELECT_LO:
        if (count < 1) break;
        bin_select_ = (bin_select_ & 0xFFFFFFFF00000000ull) | data.Read();
        break;
      case xenos::PM4_SET_BIN_SELECT_HI:
        if (count < 1) break;
        bin_select_ = (bin_select_ & 0xFFFFFFFFull) | (uint64_t(data.Read()) << 32);
        break;
      case xenos::PM4_SET_BIN_MASK: {
        if (count < 2) break;
        const uint64_t high = data.Read();
        bin_mask_ = (high << 32) | data.Read();
        break;
      }
      case xenos::PM4_SET_BIN_SELECT: {
        if (count < 2) break;
        const uint64_t high = data.Read();
        bin_select_ = (high << 32) | data.Read();
        break;
      }
      case xenos::PM4_DRAW_INDX:
      case xenos::PM4_DRAW_INDX_2: {
        ++draws_;
#if UFC3_DEKO3D
        // DRAW_INDX starts with the visibility query word. Then the initiator and, for indices in memory (DMA),
        // their base and size, kept in their registers as the SDK's command processor does: the renderer reads
        // everything from the register mirror.
        const uint32_t skip = opcode == xenos::PM4_DRAW_INDX ? 1 : 0;
        if (count < skip + 1) break;
        if (skip) data.Read();
        const uint32_t initiator = data.Read();
        WriteRegister(rex::graphics::XE_GPU_REG_VGT_DRAW_INITIATOR, initiator);
        if (((initiator >> 6) & 0x3) == uint32_t(xenos::SourceSelect::kDMA)) {
          if (count < skip + 3) break;
          WriteRegister(rex::graphics::XE_GPU_REG_VGT_DMA_BASE, data.Read());
          WriteRegister(rex::graphics::XE_GPU_REG_VGT_DMA_SIZE, data.Read());
        }
        if (draws_<=16) REXLOG_INFO("[gpu] title DRAW #{} opcode={:02X} initiator={:08X} mode={} copy={} VS={} PS={}",
            draws_,opcode,initiator,Register(rex::graphics::XE_GPU_REG_RB_MODECONTROL)&7,
            rex::x360::EsCopia(registers_.data()),vs_ ? int(vs_->numero) : -1,ps_ ? int(ps_->numero) : -1);
        if (!EnsureRenderer()) break;
        // A copy-mode draw is a resolve and/or a clear.
        if (rex::x360::EsCopia(registers_.data())) {
          destinos_->Copiar(rex::x360::LeerRegistrosCopia(registers_.data()));
          break;
        }
        Draw();
#else
        (void)data;
#endif
        break;
      }
#if UFC3_DEKO3D
      case xenos::PM4_IM_LOAD: {
        // Microcode in GPU memory; the type (0 VS, 1 PS) in the two low bits of the address.
        if (count < 2) break;
        const uint32_t address_type = data.Read();
        const uint32_t words = data.Read() & 0xFFFF;
        const uint32_t type = address_type & 0x3;
        if (type > 1 || !words) break;
        const uint8_t* source = memory_->TranslatePhysical(address_type & ~uint32_t(0x3));
        microcode_.resize(words);
        for (uint32_t i = 0; i < words; ++i) {
          microcode_[i] = rex::memory::load_and_swap<uint32_t>(source + size_t(i) * 4);
        }
        ShaderLoaded(type, address_type & ~uint32_t(0x3));
        break;
      }
      case xenos::PM4_IM_LOAD_IMMEDIATE: {
        // Microcode inside the packet (D3D's copy path, patched there).
        if (count < 2) break;
        const uint32_t type = data.Read() & 0x3;
        const uint32_t words = data.Read() & 0xFFFF;
        if (type > 1 || !words || words > count - 2) break;
        microcode_.resize(words);
        for (uint32_t i = 0; i < words; ++i) {
          microcode_[i] = data.Read();
        }
        ShaderLoaded(type, 0);
        break;
      }
#endif
      default:
        // IM_LOAD, IM_LOAD_IMMEDIATE, INVALIDATE_STATE, NOP...: nothing the game waits for.
        break;
    }
  }

#if UFC3_DEKO3D
  // PA_SC_WINDOW_OFFSET..SCISSOR_BR, PA_CL_VPORT_*, PA_CL_CLIP_CNTL, PA_SU_SC_MODE_CNTL, PA_CL_VTE_CNTL and
  // PA_SU_VTX_CNTL: the viewport/scissor state the renderer caches (as the SDK's command processor).
  static bool EsRegistroDeEncuadre(uint32_t index) {
    if (index - 0x2080 > 0x2302 - 0x2080) return false;
    return index <= 0x2082 || (index >= 0x210F && index <= 0x2114) || (index >= 0x2204 && index <= 0x2206) ||
           index == 0x2302;
  }

  // An IM_LOAD / IM_LOAD_IMMEDIATE of type 0 (VS) or 1 (PS), its microcode in microcode_ (host order).
  void ShaderLoaded(uint32_t type, uint32_t physical) {
    struct CpuTimer {
      Clock::time_point begin; uint64_t& total;
      ~CpuTimer(){total+=uint64_t(std::chrono::duration_cast<std::chrono::nanoseconds>(Clock::now()-begin).count());}
    } timer{Clock::now(),shader_reload_ns_};
    // Re-identification has no guest-visible side effects for an exact repeat.
    if(type==0 && ufc3::gpu::shader_reload::Reuse(vs_!=nullptr,microcode_,vs_microcode_)) {
      vs_physical_=physical;++shader_reload_vs_skipped_;return;
    }
    if(type==1 && ufc3::gpu::shader_reload::Reuse(ps_!=nullptr,microcode_,ps_microcode_)) {
      ++shader_reload_ps_skipped_;return;
    }
    ++shader_reload_identified_;

    const uint64_t exact_hash=XXH3_64bits(microcode_.data(),microcode_.size()*sizeof(uint32_t));
    const auto* entry=identification_cache_.Find(type,exact_hash,microcode_);
    if(entry)++identification_cache_hits_;
    else{
      entry=ufc3::shaders::Global().Identificar(type==0,physical,microcode_);
      identification_cache_.Store(type,exact_hash,microcode_,entry);
    }
    const auto bootstrap_id=ufc3::shaders::bootstrap::Find(type==0,microcode_);
    if (entry && bootstrap_id<6)
      bootstrap_stage_bits_.fetch_or(1u<<bootstrap_id,std::memory_order_release);
    if (type == 1) {
      ps_ = entry;
      ps_microcode_ = microcode_;
      return;
    }
    // A fetch may change at any instruction, even with identical first/middle/last words.
    const size_t n = microcode_.size();
    if (physical && entry && entry == vs_ && physical == vs_physical_ && n &&
        ufc3::gpu::shader_state::Equal(microcode_,vs_microcode_)) return;
    vs_physical_ = physical;
    vs_ = entry;
    vs_microcode_ = microcode_;  // patched by D3D: the vertex input is read from here
    // The same microcode keeps its generation, so the renderer's per-generation caches stay valid.
    const uint64_t key = XXH3_64bits(vs_microcode_.data(), vs_microcode_.size() * sizeof(uint32_t)) ^
                         vs_microcode_.size();
    auto [it, inserted] = vs_generations_.try_emplace(key, vs_generations_.size() + 1);
    generacion_vs_ = it->second;
  }

  void Draw() {
    ++geometria_;
    namespace g = rex::graphics;
    // Depth only (RB_MODECONTROL 5): the GPU runs no pixel shader, so the VS is enough.
    const bool depth_only = (Register(g::XE_GPU_REG_RB_MODECONTROL) & 0x7) == 5;
    const uint32_t msaa = (Register(g::XE_GPU_REG_RB_SURFACE_INFO) >> 16) & 0x3;
    // Which way the scene's depth test goes, for the depth value of the emulated clears.
    if (!msaa && (Register(g::XE_GPU_REG_RB_DEPTHCONTROL) & 0x2)) {
      const uint32_t zfunc = (Register(g::XE_GPU_REG_RB_DEPTHCONTROL) >> 4) & 0x7;
      if (zfunc == 4 || zfunc == 6) ++depth_greater_; else if (zfunc == 1 || zfunc == 3) ++depth_less_;
    }
    if (!vs_) {
      ++sin_vs_;
      // A real draw whose VS was not identified (not a Direct3D clear): which microcode, once each.
      if (!msaa && unknown_vs_logged_.size() < 16) {
        const uint64_t key = XXH3_64bits(vs_microcode_.data(), vs_microcode_.size() * sizeof(uint32_t));
        if (unknown_vs_logged_.insert(key).second) {
          REXLOG_WARN("[gpu] draw skipped, VS not identified: microcode {:016X} ({} words, first {:08X} {:08X} "
                      "{:08X}), target c0 {:08X} pitch {}, PS n{}",
                      key, vs_microcode_.size(), vs_microcode_.size() > 0 ? vs_microcode_[0] : 0,
                      vs_microcode_.size() > 1 ? vs_microcode_[1] : 0, vs_microcode_.size() > 2 ? vs_microcode_[2] : 0,
                      Register(g::XE_GPU_REG_RB_COLOR_INFO), Register(g::XE_GPU_REG_RB_SURFACE_INFO) & 0x3FFF,
                      ps_ ? int(ps_->numero) : -1);
        }
      }
      return;
    }
    if (!ps_ && !depth_only) {
      ++sin_ps_;
      return;
    }
    // Diagnostics (Report): formats and primitive types of what is sent.
    const uint32_t mask = Register(rex::graphics::XE_GPU_REG_RB_COLOR_MASK);
    static constexpr uint32_t kColorInfo[4] = {
        rex::graphics::XE_GPU_REG_RB_COLOR_INFO, rex::graphics::XE_GPU_REG_RB_COLOR1_INFO,
        rex::graphics::XE_GPU_REG_RB_COLOR2_INFO, rex::graphics::XE_GPU_REG_RB_COLOR3_INFO};
    for (uint32_t i = 0; i < 4 && ps_ && !depth_only; ++i) {
      if (((mask >> (i * 4)) & 0xF) && ((ps_->salidas >> i) & 0x1)) {
        ++color_formats_[(Register(kColorInfo[i]) >> 16) & 0xF];
      }
    }
    if (Register(rex::graphics::XE_GPU_REG_RB_DEPTHCONTROL) & 0x6) {  // Z test or Z write
      ++depth_formats_[(Register(rex::graphics::XE_GPU_REG_RB_DEPTH_INFO) >> 16) & 0x1];
    }
    ++primitive_types_[Register(rex::graphics::XE_GPU_REG_VGT_DRAW_INITIATOR) & 0x1F];
    {
      // Indexed draws by index size and byte order (VGT_DMA_SIZE bits 30-31): 16-bit indices in k8in32 or k16in32
      // were read unswapped by the SDK.
      const uint32_t init = Register(rex::graphics::XE_GPU_REG_VGT_DRAW_INITIATOR);
      if (((init >> 6) & 0x3) == 0) {  // source select: DMA (an index buffer)
        ++index_orders_[((init >> 11) & 0x1) * 4 + (Register(rex::graphics::XE_GPU_REG_VGT_DMA_SIZE) >> 30)];
      }
    }

    rex::x360::PeticionDibujo request;
    request.registros = registers_.data();
    request.vs = vs_;
    request.ps = ps_;
    request.vs_microcodigo = vs_microcode_;
    request.generacion_vs = generacion_vs_;
    request.generacion_constantes_vs = generacion_constantes_vs_;
    request.generacion_constantes_ps = generacion_constantes_ps_;
    request.generacion_fetch = generacion_fetch_;
    request.generacion_encuadre = generacion_encuadre_;
    ++enviados_;
    destinos_->Dibujar(request);
    if (msaa) {
      ++generacion_encuadre_;  // back to the mirror's for the next draw
      ++msaa_draws_;
    }
  }


#endif

  // EVENT_WRITE_ZPD, as the SDK's CommandProcessor::ExecutePacketType3_EVENT_WRITE_ZPD: D3D marks the
  // structure with 0xFFFFFEED on Issue(END), and the counts are faked.
  void OcclusionQuery(uint32_t address) {
    REXLOG_ERROR("[gpu] unsupported real occlusion query at {:08X}", address);
    rex::FlushLogging(); svcExitProcess();
  }

  std::array<uint32_t, 19> me_initialization_{};
  std::atomic<bool> me_init_seen_{false};
  std::atomic<uint32_t> bootstrap_stage_bits_{0};
  uint32_t probe_buffer_ = 0;
  std::unique_ptr<rex::ui::ViNWindowSurface> surface_;
  std::unique_ptr<rex::ui::GraphicsProvider> provider_;
  std::unique_ptr<rex::ui::Presenter> presenter_;
  std::unique_ptr<rex::x360::DestinosNativos> destinos_;  // the universal deko renderer backend
  rex::runtime::FunctionDispatcher* dispatcher_ = nullptr;
  rex::system::KernelState* kernel_state_ = nullptr;
  rex::memory::Memory* memory_ = nullptr;
  bool mmio_registered_ = false;
  std::atomic<bool> active_{false};

  std::vector<uint32_t> registers_;
  uint64_t bin_mask_ = ~uint64_t(0);
  uint64_t bin_select_ = ~uint64_t(0);

  std::atomic<uint32_t> callback_{0};
  std::atomic<uint32_t> callback_data_{0};
  std::atomic<uint32_t> ring_base_{0};
  std::atomic<uint32_t> ring_words_{0};
  std::atomic<uint32_t> ring_generation_{0};
  std::atomic<uint32_t> write_pointer_{0};
  std::atomic<uint32_t> read_pointer_writeback_{0};
  std::atomic<uint32_t> counter_{0};  // vblanks + swaps, for EVENT_WRITE_SHD
  std::atomic<uint64_t> vblanks_{0};
  FrameReady frame_ready_;
  IdlePaintGate idle_paint_;
  bool async_present_ = false;
  std::mutex ring_mutex_;
  std::condition_variable ring_cv_;
  rex::system::object_ref<rex::system::XHostThread> ring_thread_;
  rex::system::object_ref<rex::system::XHostThread> vblank_thread_;

  // Only the ring thread touches these.
#if UFC3_DEKO3D
  ufc3::gpu::shader_identification::Cache<rex::x360::EntradaShader> identification_cache_;
  uint64_t identification_cache_hits_=0;
  std::vector<uint32_t> ps_microcode_;
  uint64_t shader_reload_vs_skipped_=0,shader_reload_ps_skipped_=0,shader_reload_identified_=0,shader_reload_ns_=0;
  std::vector<uint32_t> microcode_;     // the last IM_LOAD, host byte order
  std::vector<uint32_t> vs_microcode_;  // the last VS load, as D3D patched it
  const rex::x360::EntradaShader* vs_ = nullptr;
  const rex::x360::EntradaShader* ps_ = nullptr;
  std::unordered_map<uint64_t, uint64_t> vs_generations_;
  uint64_t generacion_vs_ = 0, generacion_constantes_vs_ = 0, generacion_constantes_ps_ = 0;
  uint64_t generacion_fetch_ = 0, generacion_encuadre_ = 0;
  uint64_t geometria_ = 0, enviados_ = 0, sin_vs_ = 0, sin_ps_ = 0;
  std::array<uint64_t, 16> color_formats_{};
  std::array<uint64_t, 2> depth_formats_{};
  std::array<uint64_t, 32> primitive_types_{};
  std::unordered_set<std::string> clear_shapes_;  // EmulateClear
  uint32_t clear_rect_ = 0;          // guest buffer with the emulated clears' rectangle
  uint64_t depth_greater_ = 0, depth_less_ = 0, clears_ = 0, clears_logged_ = 0, msaa_draws_ = 0;
  std::array<uint64_t, 8> index_orders_{};
  uint32_t vs_physical_ = 0;
  uint32_t syncs_reported_ = 0;
  uint64_t clears_logged_1x_ = 0;
  std::unordered_set<uint64_t> unknown_vs_logged_;
#endif
  uint64_t swaps_ = 0, draws_ = 0, packets_ = 0, waits_cut_short_ = 0;
  uint64_t reg_mem_waits_ = 0, reg_mem_wait_ns_ = 0;  // WAIT_REG_MEM that had to wait, and how long in total
  uint64_t reported_swaps_ = 0, reported_draws_ = 0, reported_packets_ = 0;
  Clock::time_point last_report_;
};

}  // namespace

std::unique_ptr<rex::system::IGraphicsSystem> CreateGraphicsSystem() {
  return std::make_unique<RingGraphicsSystem>();
}

bool ActivateGraphics(rex::system::IGraphicsSystem* system) {
  auto* gpu = dynamic_cast<RingGraphicsSystem*>(system);
  return gpu && gpu->Activate();
}
bool GraphicsEnginesReady(rex::system::IGraphicsSystem* system) {
  auto* gpu = dynamic_cast<RingGraphicsSystem*>(system);
  return gpu && gpu->EnginesReady();
}
void PaintGraphics(rex::system::IGraphicsSystem* system) {
  if (auto* gpu = dynamic_cast<RingGraphicsSystem*>(system)) gpu->Paint();
}
}  // namespace ufc3::gpu

// Optional upstream profiling hook; this app uses its own log counters.
extern "C" void RexSwitchPerfCount(unsigned) {}
extern "C" const char* RexSwitchLogDir() { return "sdmc:/switch/ufc3/"; }
