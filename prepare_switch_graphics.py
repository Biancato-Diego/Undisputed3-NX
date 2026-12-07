"""Adapt pinned native renderer sources to the existing UFC3 runtime ABI.

No generated PPC instructions are changed. Graphics-only headers stay outside
the runtime header digest so unrelated kernel/audio objects remain reusable.
"""
from pathlib import Path
from prepare_overlay import patch_draws as overlay_draws, patch_destinos as overlay_destinos
from prepare_shader_reload import patch as shader_reload_gpu
from prepare_performance_profile import patch_draws as performance_draws, patch_gpu as performance_gpu
from prepare_shader_state import patch_gpu as patch_shader_state_gpu, patch_library as patch_shader_state_library
import re
from prepare_render_progress import patch_compiler, patch_gpu_render_progress, patch_presenter_progress, patch_driver_initializer
from prepare_bootstrap_graphics import patch_shader_library, patch_bootstrap_gpu, write_bootstrap_fixture
from prepare_integer_vertices import patch_integer_vertices
from prepare_manual_vfetch import patch_draws, patch_glsl
from prepare_resolve_formats import patch_destinos, patch_texturas
import prepare_material_formats as material
from prepare_resolve_clears import patch as patch_resolve_clears
from prepare_texture_fetch_cache import patch as patch_texture_fetch_cache
from prepare_texture_fetch_cache import patch_textures as patch_fetch_policy
from prepare_render_performance import patch as patch_render_performance
from prepare_render_performance import patch_draws as patch_geometry_diagnostics
from prepare_instanced_fetch import patch as patch_instanced_fetch
from prepare_precompiled_instances import patch as patch_precompiled_instances
from prepare_vertex_textures import patch as patch_vertex_textures
from prepare_texture_quality import patch as texture_quality_draws
from prepare_wait_diagnostics import patch as wait_diagnostics
from prepare_pm4_constants import patch as pm4_constants
from prepare_frame_pipeline import header as pipeline_header, draws as pipeline_draws, destinos as pipeline_destinos
from prepare_cpu_performance import destinos as cpu_destinos, draws as cpu_draws
from prepare_fsr import destinos as fsr_destinos, header as fsr_header
write_bootstrap_fixture()

ROOT = Path(__file__).resolve().parent
SDK = ROOT / 'external/rex-deps/rexglue-sdk-nx-678f3ff20ef4229b2653410da7e8328973b2f081'
REF = ROOT / 'external/rex-deps/dantes-inferno-nx-fad1e7e0202c98425a6dc6d267d22f06b53f47f2'
OLD = ROOT / 'external/rexglue-source/rexglue-sdk-0.10.0'
OUT = ROOT / 'game/ports/switch/graphics'
OUT.mkdir(parents=True, exist_ok=True)
def put(name, text):
    path = OUT / name
    path.parent.mkdir(parents=True, exist_ok=True)
    if not path.exists() or path.read_text(encoding='utf-8') != text:
        path.write_text(text, encoding='utf-8')
def rewrite(text, old, new):
    assert old in text, old[:100]
    return text.replace(old, new)

put('include/rex/x360/deko/render.h',pipeline_header(fsr_header((SDK/'include/rex/x360/deko/render.h').read_text())))
put('dibujos.cpp',cpu_draws(texture_quality_draws(overlay_draws(performance_draws(patch_vertex_textures(patch_precompiled_instances(patch_instanced_fetch(patch_geometry_diagnostics(patch_texture_fetch_cache(material.dibujos(patch_draws(patch_integer_vertices((SDK/'src/x360/deko/dibujos.cpp').read_text(encoding='utf-8'))))))))))))))
put('glsl.cpp',patch_glsl((SDK/'src/ui/deko3d/glsl.cpp').read_text(encoding='utf-8')))

put('dibujos.cpp',pipeline_draws((OUT/'dibujos.cpp').read_text()))
destinos=(SDK/'src/x360/deko/destinos.cpp').read_text(encoding='utf-8')
destinos=rewrite(destinos,'constexpr uint32_t kBytesLecturaRanura = 256u << 10;',
                 'constexpr uint32_t kBytesLecturaRanura = 4u << 20; // UFC3 cube/character readback burst')
put('destinos.cpp',cpu_destinos(fsr_destinos(overlay_destinos(patch_render_performance(patch_resolve_clears(material.destinos(patch_destinos(destinos)))).replace('"capturas"','"capturas-0.150"')))))
put('texturas.cpp',patch_fetch_policy(material.texturas(patch_texturas((SDK/'src/x360/deko/texturas.cpp').read_text(encoding='utf-8')))))

put('destinos.cpp',pipeline_destinos((OUT/'destinos.cpp').read_text()))

put('include/rex/ui/surface_switch.h', '''#pragma once
#include <rex/ui/surface.h>
#include <switch.h>
namespace rex::ui {
// Extends the enum numerically without changing the existing Surface ABI.
inline constexpr auto kViNWindowType = static_cast<Surface::TypeIndex>(5);
inline constexpr Surface::TypeFlags kViNWindowFlag = 1u << 5;
class ViNWindowSurface final : public Surface {
 public:
  explicit ViNWindowSurface(NWindow* window) : window_(window) {}
  TypeIndex GetType() const override { return kViNWindowType; }
  NWindow* window() const { return window_; }
 protected:
  bool GetSizeImpl(uint32_t& width, uint32_t& height) const override {
    width = 1280; height = 720; return window_ != nullptr;
  }
 private: NWindow* window_;
};
}
''')

text = (SDK / 'src/ui/deko3d/presentador.cpp').read_text(encoding='utf-8')
begin = text.index('// ---- Dear ImGui\n')
end = text.index('}  // namespace\n', begin)
text = text[:begin] + text[end:]
text = text.replace('rex::ui::Surface::kTypeFlag_ViNWindow', 'rex::ui::kViNWindowFlag')
text = text.replace('rex::ui::Surface::kTypeIndex_ViNWindow', 'rex::ui::kViNWindowType')
text = text.replace('    ShutdownPaintThread();', '    // The standalone app paints on main; no desktop paint worker exists.')
begin = text.index('  auto d = std::make_unique<DibujanteDeko3d>')
end = text.index('\n}', begin)
text = text[:begin] + '  return nullptr;  // No desktop overlay in the standalone homebrew.' + text[end:]
text = patch_presenter_progress(text)
put('presentador_switch.cpp', text)

text = (OLD / 'src/ui/presenter.cpp').read_text(encoding='utf-8')
# This app owns a libnx NWindow directly. The old desktop Presenter requires a
# desktop Window object even though its mailbox and surface work independently.
# Keep its locking/mailbox flow; use explicit main-thread paint ticks instead.
text = rewrite(text, 'assert_false(new_surface && !new_window);', 'assert_false(new_window);')
text = rewrite(text, 'window_ == new_window && (!window_ || surface_ == new_surface)',
               'window_ == new_window && surface_ == new_surface')
text = text.replace('old_window->SetPresenter(nullptr);', '(void)old_window;')
text = rewrite(text, '  assert_not_null(window_);', '''  // The standalone app has a Surface and an explicit main-thread paint pump.
  // No desktop Window is needed to invalidate its mailbox / paint connection.
  assert_false(window_);''')
text = text.replace('window_->RequestPaint();', 'ui_thread_paint_requested_.store(true, std::memory_order_relaxed);')
put('presenter_switch.cpp', text)

for name in ('dante_gpu.h', 'dante_shaders.h', 'dante_shaders.cpp'):
    text = (REF / 'dante/src' / name).read_text(encoding='utf-8')
    text = text.replace('dante_shaders', 'ufc3_shaders').replace('dante_gpu', 'ufc3_gpu').replace('dante::', 'ufc3::')
    if name.endswith('.cpp'):
        text = text.replace('e.vertices = shader.vertices;', 'e.vertices = shader.vertices;\n  e.ubicaciones_por_orden = true;')
        text = text.replace('(e.vertices ? 256u : 224u)', '256u')
        text = re.sub(r'^      elemento\.(manual|redondeado) = .*?;\n', '', text, flags=re.M)
    if name == 'dante_shaders.cpp': text = patch_shader_state_library(patch_driver_initializer(patch_shader_library(text)))
    put(name.replace('dante_', 'ufc3_'), text)
for name in ('ds_shader_library.h', 'ds_shader_library.cpp'):
    put(name, (REF / 'shaders' / name).read_text(encoding='utf-8'))

text = (REF / 'dante/src/dante_gpu.cpp').read_text(encoding='utf-8')
text = text.replace('dante_gpu', 'ufc3_gpu').replace('dante_shaders', 'ufc3_shaders').replace('dante::', 'ufc3::')
text = text.replace('DANTE_DEKO3D', 'UFC3_DEKO3D')
neutral_bools = ['nfsmw_nativo_pcf_barato', 'nfsmw_nativo_saltar_invisibles', 'nfsmw_nativo_sin_desenfoque',
                 'nfsmw_nativo_z_temprana', 'nfsmw_nativo_cielo_aplazado', 'nfsmw_nativo_sin_ps_sin_color',
                 'nfsmw_nativo_sombra_minimo', 'nfsmw_nativo_frontal_perezoso', 'nfsmw_dk_geometria_muestreo',
                 'nfsmw_dk_compilar_en_fondo']
declarations = 'REXCVAR_DECLARE(bool, host_present_from_non_ui_thread);\n'
declarations += 'REXCVAR_DECLARE(int32_t, nfsmw_nativo_sombras_sesgo_pendiente);\n'
declarations += 'REXCVAR_DECLARE(int32_t, deko_volcar_pasos);\n'
declarations += ''.join(f'REXCVAR_DECLARE(bool, {n});\n' for n in neutral_bools)
text = text.replace('namespace ufc3::gpu {', declarations + 'namespace ufc3::gpu {')
text = text.replace('#include <rex/ui/windowed_app_context.h>',
                    '#include <rex/ui/surface_switch.h>\n#include <rex/system/mmio_handler.h>')
text = text.replace('    app_context_ = app_context;', '    (void)app_context;')
start = text.index('    auto create = [this]()')
end = text.index('    if (!presenter_)', start)
text = text[:start] + '    presenter_ = provider_->CreatePresenter();\n' + text[end:]
# Guest setup registers MMIO but leaves ownership of the display with the
# diagnostic console until main explicitly activates the backend after tests.
start = text.index('    if (active_.exchange(true))')
end = text.index('    last_report_ = Clock::now();', start)
setup = text[start:end]
replacement = '''    return X_STATUS_SUCCESS;
  }

  bool Activate() {
    if (active_.load()) return true;
    if (!memory_ || SetupPresentation(nullptr) != X_STATUS_SUCCESS) return false;
    REXCVAR_SET(host_present_from_non_ui_thread, false);
    surface_ = std::make_unique<rex::ui::ViNWindowSurface>(nwindowGetDefault());
    presenter_->SetWindowSurfaceFromUIThread(nullptr, surface_.get());
    REXCVAR_SET(nfsmw_sombras_sin_vegetacion, false);
    REXCVAR_SET(nfsmw_nativo_ps_solo_alfa, false);
    REXCVAR_SET(nfsmw_nativo_sombras_sesgo_pendiente, 0);
    REXCVAR_SET(nfsmw_dk_perfil_gpu_s, 0);
    if (!ufc3::shaders::Global().Cargar("sdmc:/switch/ufc3/ufc3_shaders.dslib")) return false;
    active_.store(true);
'''
text = text[:start] + replacement + text[end:]
text = text.replace('    REXCVAR_SET(nfsmw_sombras_sin_vegetacion, false);',
                    ''.join(f'    REXCVAR_SET({n}, false);\n' for n in neutral_bools) +
                    '    REXCVAR_SET(nfsmw_sombras_sin_vegetacion, false);')
text = rewrite(text, '    REXCVAR_SET(nfsmw_dk_perfil_gpu_s, 0);',
               '''    REXCVAR_SET(nfsmw_dk_perfil_gpu_s, 0);
    REXCVAR_SET(deko_volcar_pasos, 0);
    ufc3::gpu::capture::enabled = REXCVAR_GET(deko_volcar_pasos)>0;
    REXLOG_INFO("[render-capture] enabled intermediate frames: {}",REXCVAR_GET(deko_volcar_pasos));''')
# Check native thread creation. A partially initialized backend must not claim
# engine readiness or allow the guest to wait on a reader that never started.
text = text.replace('    vblank_thread_->Create();', '''    if (vblank_thread_->Create() != X_STATUS_SUCCESS) {
      active_.store(false); vblank_thread_.reset(); return false;
    }''')
text = text.replace('    ring_thread_->Create();', '''    if (ring_thread_->Create() != X_STATUS_SUCCESS) {
      ring_thread_.reset(); Shutdown(); return false;
    }''')
text = text.replace('    REXLOG_INFO("[gpu] ring reader started");\n    return X_STATUS_SUCCESS;',
                    '    REXLOG_INFO("[gpu] ring reader started; native display attached");\n    return VerifyRing();')
text = text.replace('  bool has_presentation()', '''  bool VerifyRing() {
    // Drive the real worker via its registered MMIO handler. The completion
    // marker is read only after the worker publishes its read-pointer update.
    probe_buffer_ = memory_->SystemHeapAlloc(4096, 4096, rex::memory::kSystemHeapPhysical);
    if (!probe_buffer_) return false;
    auto* words = memory_->TranslateVirtual<rex::be<uint32_t>*>(probe_buffer_);
    std::memset(words, 0, 4096);
    const uint32_t physical = memory_->GetPhysicalAddress(probe_buffer_);
    words[0] = xenos::MakePacketType3(xenos::PM4_MEM_WRITE, 2);
    words[1] = (physical + 512) | 2;  // 8-in-32: guest big-endian dword
    words[2] = 0x13579BDF;
    words[128] = 0;
    words[129] = 0xFFFFFFFF;
    InitializeRingBuffer(physical, 4);  // 32 words
    EnableReadPointerWriteBack(physical + 516, 0);
    auto* handler = rex::runtime::MMIOHandler::global_handler();
    uint32_t readback = 0;
    if (!handler || !handler->CheckStore(kMmioBase + kRegCpRbWptr * 4, 3) ||
        !handler->CheckLoad(kMmioBase + kRegCpRbWptr * 4, &readback) || readback != 3) return false;
    const auto deadline = Clock::now() + std::chrono::seconds(3);
    while (uint32_t(words[129]) != 3 && Clock::now() < deadline)
      rex::thread::Sleep(std::chrono::milliseconds(1));
    const bool okay = uint32_t(words[129]) == 3 && uint32_t(words[128]) == 0x13579BDF;
    read_pointer_writeback_.store(0);
    ring_base_.store(0); ring_words_.store(0); write_pointer_.store(0);
    ring_generation_.fetch_add(1);
    REXLOG_INFO("Native GPU MMIO / real ring worker / PM4 MEM_WRITE / read-pointer writeback: {}", okay ? "PASS" : "FAIL");
    return okay;
  }
  bool has_presentation()''')
text = text.replace('  bool has_presentation()', '''  bool EnginesReady() const { return active_.load() && provider_ && presenter_; }
  void Paint() { if (presenter_) presenter_->PaintFromUIThread(true); }
  bool has_presentation()''')
text = text.replace('      if (app_context_) {\n        app_context_->CallInUIThreadSynchronous([this]() { presenter_.reset(); });\n      }',
                    '      presenter_->SetWindowSurfaceFromUIThread(nullptr, nullptr);')
text = text.replace('  rex::ui::WindowedAppContext* app_context_ = nullptr;',
                    '  uint32_t probe_buffer_ = 0;\n  std::unique_ptr<rex::ui::ViNWindowSurface> surface_;')
# No fabricated occlusion counts. Stop explicitly until a real query is wired.
start = text.index('  void OcclusionQuery(uint32_t address)')
end = text.index('\n  uint32_t probe_buffer_', start)
text = text[:start] + '''  void OcclusionQuery(uint32_t address) {
    REXLOG_ERROR("[gpu] unsupported real occlusion query at {:08X}", address);
    rex::FlushLogging(); svcExitProcess();
  }
''' + text[end:]
text = text.replace('constexpr int32_t kFakeSampleCount = 1000;', '[[maybe_unused]] constexpr int32_t kUnusedReferenceSamples = 0;')
text = text.replace('going on', 'stopping')
text = text.replace('''            break;
          }
          waited = true;''', '''            rex::FlushLogging(); svcExitProcess();
          }
          waited = true;''')
# Do not infer Dead Space's clear shaders from an unknown UFC shader or rescale
# multisampled game surfaces heuristically. Unsupported stages remain visible.
start = text.index('    // Direct3D clears a target')
end = text.index('    if (!vs_) {', start)
text = text[:start] + text[end:]
start = text.index('    AliasScope alias(*this);', text.index('  void Draw()'))
end = text.index('    request.vs = vs_;', start)
text = text[:start] + text[end:]
# Remove unreachable, game-specific clear/alias heuristics as well.
start = text.index('  // The register mirror with a multisampled surface')
end = text.index('\n#endif', start)
text = text[:start] + text[end:]
text = text.replace('}  // namespace ufc3::gpu', '''bool ActivateGraphics(rex::system::IGraphicsSystem* system) {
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
}  // namespace ufc3::gpu''')
text = rewrite(text, '''    words[0] = xenos::MakePacketType3(xenos::PM4_MEM_WRITE, 2);
    words[1] = (physical + 512) | 2;  // 8-in-32: guest big-endian dword
    words[2] = 0x13579BDF;''', '''    for (size_t i = 0; i < detail::kMeInitPacket.size(); ++i) words[i] = detail::kMeInitPacket[i];
    words[19] = xenos::MakePacketType3(xenos::PM4_MEM_WRITE, 2);
    words[20] = (physical + 512) | 2;
    words[21] = 0x13579BDF;''')
text = text.replace('kRegCpRbWptr * 4, 3)', 'kRegCpRbWptr * 4, 22)')
text = text.replace('readback != 3', 'readback != 22')
text = text.replace('uint32_t(words[129]) != 3', 'uint32_t(words[129]) != 22')
text = text.replace('uint32_t(words[129]) == 3 &&', 'uint32_t(words[129]) == 22 && me_init_seen_.load(std::memory_order_acquire) &&')
text = text.replace('Native GPU MMIO / real ring worker / PM4 MEM_WRITE / read-pointer writeback:',
                    'Native GPU MMIO / real ring worker / checked ME_INIT / PM4 MEM_WRITE / read-pointer writeback:')
text = rewrite(text, '      case xenos::PM4_INTERRUPT: {', '''      case xenos::PM4_ME_INIT: {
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
      case xenos::PM4_INTERRUPT: {''')
text = rewrite(text, '  uint32_t probe_buffer_ = 0;', '''  std::array<uint32_t, 19> me_initialization_{};
  std::atomic<bool> me_init_seen_{false};
  uint32_t probe_buffer_ = 0;''')
text = rewrite(text, '''    ring_words_.store(uint32_t(1) << (size_log2 + 1), std::memory_order_release);''',
               '''    write_pointer_.store(0, std::memory_order_release);
    me_init_seen_.store(false, std::memory_order_release);
    registers_[kRegCpRbWptr] = 0;
    ring_words_.store(uint32_t(1) << (size_log2 + 1), std::memory_order_release);''')
text = '#define UFC3_DEKO3D 1\n#include "me_init_packet.inc"\n' + text
text += '\n// Optional upstream profiling hook; this app uses its own log counters.\nextern "C" void RexSwitchPerfCount(unsigned) {}\n'
text += 'extern "C" const char* RexSwitchLogDir() { return "sdmc:/switch/ufc3/"; }\n'
text = patch_bootstrap_gpu(text)
text = patch_gpu_render_progress(text)
put('ufc3_gpu.cpp', wait_diagnostics(shader_reload_gpu(performance_gpu(patch_shader_state_gpu(text)))))
header = (OUT / 'ufc3_gpu.h').read_text()
header = header.replace('}  // namespace ufc3::gpu', '''bool ActivateGraphics(rex::system::IGraphicsSystem*);
bool GraphicsEnginesReady(rex::system::IGraphicsSystem*);
void PaintGraphics(rex::system::IGraphicsSystem*);
}  // namespace ufc3::gpu''')
put('ufc3_gpu.h', header)
put('LICENSE-reference-GPL-3.0.txt', (REF / 'LICENSE').read_text())
put('LICENSE-shader-library-MIT.txt', (REF / 'shaders/LICENSE.md').read_text())

def body(text, signature, replacement):
    start = text.index(signature)
    opening = text.index('{', start)
    depth, end = 1, opening + 1
    while depth:
        depth += (text[end] == '{') - (text[end] == '}')
        end += 1
    return text[:opening + 1] + '\n' + replacement + '\n' + text[end - 1:]

video = (OLD / 'src/kernel/xboxkrnl/xboxkrnl_video.cpp').read_text(encoding='utf-8')
video = video.replace('#include <rex/ui/flags.h>', '#include "ufc3_gpu.h"\n#include "me_init_packet.inc"\n#include "video_config.inc"\n#include "fullscreen_scaler.inc"\n#include <switch.h>')
video = video.replace('#include <rex/graphics/video_mode_util.h>', '')
# Keep the HD rendering path: the physical display is still720p while the guest canvas is smaller.
video=video.replace('video_mode->is_hi_def = display_width >= 1280 || display_height >= 720;', 'video_mode->is_hi_def = 1; // native output remains1280x720')
video=video.replace('flags |= mode.display_width >= 1024 ? 2 : 0;', 'flags |= mode.is_hi_def ? 2 : 0;')
video = body(video, 'uint32_t GetConfiguredVideoModeWidth()', '  return ufc3::gpu::video::Width();')
video = body(video, 'uint32_t GetConfiguredVideoModeHeight()', '  return ufc3::gpu::video::Height();')
video = body(video, 'float GetConfiguredVideoModeRefreshRate()', '  return 60.0f;')
video = video.replace('namespace {\n', '''namespace {
bool GuestRange(uint32_t address, uint32_t bytes, bool write) {
  if (!address || !bytes || uint64_t(address) + bytes > 0x100000000ull) return false;
  auto* memory = REX_KERNEL_MEMORY();
  auto* heap = memory->LookupHeap(address);
  if (!heap || memory->LookupHeap(address + bytes - 1) != heap) return false;
  const auto access = heap->QueryRangeAccess(address, address + bytes - 1);
  return access == rex::memory::PageAccess::kReadWrite ||
         (!write && access == rex::memory::PageAccess::kReadOnly);
}
void UnsupportedVideo(const char* reason) {
  REXLOG_ERROR("[gpu] unsupported video operation: {}", reason);
  rex::FlushLogging(); svcExitProcess();
}
uint32_t system_commands = 0;
uint32_t system_identifier = 0;
std::atomic<uint32_t> identifier_writeback{0};
''', 1)
video = body(video, 'u32 VdInitializeEngines_entry(', '''  auto* graphics = REX_KERNEL_STATE()->emulator()->graphics_system();
  const bool ready = ufc3::gpu::GraphicsEnginesReady(graphics);
  if (!ready || !GuestRange(pfp_ptr.guest_address(), 4, false) ||
      !GuestRange(me_ptr.guest_address(), 4, false)) {
    REXLOG_ERROR("[gpu] VdInitializeEngines rejected: backend={} PFP={:08X} ME={:08X}",
                 ready, pfp_ptr.guest_address(), me_ptr.guest_address());
    return 0;
  }
  REXLOG_INFO("[gpu] VdInitializeEngines: native deko3d device/presenter/ring workers ready; callback {:08X}; Xenos firmware replaced by native commands",
              uint32_t(callback));
  return 1;''')
video = body(video, 'void VdShutdownEngines_entry()', '''  // XDK probes use an initialize/shutdown pair before ring installation.
  // Provider ownership belongs to Runtime; no pending GPU work is discarded.
  REXLOG_INFO("[gpu] XDK engine probe released; native device remains owned by Runtime");''')
video = body(video, 'void VdGetSystemCommandBuffer_entry(', '''  if (!GuestRange(p0_ptr.guest_address(), 0x94, true) || !GuestRange(p1_ptr.guest_address(), 4, true))
    UnsupportedVideo("invalid system command output");
  if (!system_commands) {
    system_commands = REX_KERNEL_MEMORY()->SystemHeapAlloc(4096, 4096, memory::kSystemHeapPhysical);
    system_identifier = REX_KERNEL_MEMORY()->SystemHeapAlloc(32, 32, memory::kSystemHeapPhysical);
    if (!system_commands || !system_identifier) UnsupportedVideo("system command allocation failed");
    auto* commands = REX_KERNEL_MEMORY()->TranslateVirtual<rex::be<uint32_t>*>(system_commands);
    for (size_t i = 0; i < 1024; ++i) commands[i] = rex::graphics::xenos::MakePacketType2();
    std::memset(REX_KERNEL_MEMORY()->TranslateVirtual(system_identifier), 0, 32);
  }
  p0_ptr.Zero(0x94);
  memory::store_and_swap<uint32_t>(p0_ptr, system_commands);
  memory::store_and_swap<uint32_t>(p1_ptr, system_identifier);''')
video = body(video, 'void VdSetSystemCommandBufferGpuIdentifierAddress_entry(', '''  const uint32_t address = unk.guest_address();
  // UFC3 explicitly unregisters this destination with NULL before ring setup.
  if (address && !GuestRange(address, 4, true)) UnsupportedVideo("invalid system identifier writeback");
  identifier_writeback.store(address, std::memory_order_release);
  // Registration itself is not a GPU completion and must preserve its value.
  REXLOG_INFO("[gpu] system GPU identifier destination {}: {:08X}", address ? "registered" : "unregistered", address);''')
video = body(video, 'u32 VdInitializeScalerCommandBuffer_entry(', """  const uint32_t logical=ufc3::gpu::scaler::Size(ufc3::gpu::video::Width(),ufc3::gpu::video::Height());
  const bool buffer_ok=ufc3::gpu::scaler::ValidBuffer(dest_ptr.guest_address(),uint32_t(dest_count))&&
      GuestRange(dest_ptr.guest_address(),uint32_t(dest_count)*4,true);
  const bool frame_ok=ufc3::gpu::scaler::Supported(scaler_source_xy,scaler_source_wh,scaled_output_xy,scaled_output_wh,front_buffer_wh,logical);
  REXLOG_INFO("[video-scaler] source_xy={:08X} source_wh={:08X} output_xy={:08X} output_wh={:08X} front_wh={:08X} words={} buffer={} fullscreen={}; native output1280x720, actual source retained",
    uint32_t(scaler_source_xy),uint32_t(scaler_source_wh),uint32_t(scaled_output_xy),uint32_t(scaled_output_wh),uint32_t(front_buffer_wh),uint32_t(dest_count),buffer_ok,frame_ok);
  if(!buffer_ok||!frame_ok)UnsupportedVideo("unsupported scaler rectangle or invalid command output");
  // Delegate the complete frame to the existing native presenter. Do not
  // execute Xenos display firmware or downsample a720p frame to claim540p rendering.
  auto dest=dest_ptr.as_array<uint32_t>();
  for(size_t i=0;i<uint32_t(dest_count);++i)dest[i]=rex::graphics::xenos::MakePacketType2();
  return uint32_t(dest_count);""")
video = body(video, 'u32 VdPersistDisplay_entry(', '''  if (!ufc3::gpu::GraphicsEnginesReady(REX_KERNEL_STATE()->emulator()->graphics_system())) return 0;
  if (unk1_ptr) {
    if (!GuestRange(unk1_ptr.guest_address(), 4, true)) return 0;
    auto* heap = REX_KERNEL_MEMORY()->LookupHeapByType(true, 16 * 1024);
    uint32_t allocation = 0;
    if (!heap || !heap->Alloc(64, 32, memory::kMemoryAllocationReserve | memory::kMemoryAllocationCommit,
                            memory::kMemoryProtectRead | memory::kMemoryProtectWrite, false, &allocation)) return 0;
    *unk1_ptr = allocation;
  }
  return 1;''')
# The existing variable provider remains authoritative, avoiding duplicate
# registration and a second set of GPU clock / critical section guest objects.
start = video.index('void RegisterVideoExports(')
end = video.index('}  // namespace rex::kernel::xboxkrnl', start)
video = video[:start] + video[end:]
video += '''
namespace ufc3::gpu {
// Export 479 has an old, misleading name in SDK symbol tables. Only the
// observed UFC3 ME_INIT verification call is implemented here. No APC work,
// firmware execution or arbitrary packet success is manufactured.
uint32_t VerifyLegacyMeInit(uint32_t address, uint32_t count) {
  if ((address & 3) || count != detail::kMeInitPacket.size() || !GuestRange(address, 76, false))
    return 0xC000000D;  // invalid input, without touching guest memory
  std::array<uint32_t, 19> words{};
  const auto* input = REX_KERNEL_MEMORY()->TranslateVirtual<rex::be<uint32_t>*>(address);
  for (size_t i = 0; i < words.size(); ++i) words[i] = input[i];
  if (!detail::MatchesMeInit(words)) {
    REXLOG_WARN("[gpu] ordinal 479 rejected an unsupported initialization packet at {:08X}", address);
    return 0xC00000BB;
  }
  REXLOG_INFO("[gpu] ordinal 479 verified the title ME_INIT packet at {:08X}; bytes unchanged", address);
  return 0;
}
}
'''
put('xboxkrnl_video_native.cpp', video)
print('Prepared native graphics adapters (device validation pending on hardware).')

put('compilador.cpp', patch_compiler((SDK / 'src/ui/deko3d/compilador.cpp').read_text(encoding='utf-8')))
put('ufc3_gpu.cpp',pm4_constants((OUT/'ufc3_gpu.cpp').read_text()))
import prepare_frame_batch as frame_batch
put('ufc3_gpu.cpp',(OUT/'ufc3_gpu.cpp').read_text().replace('#include "pm4_constant_block.inc"','#include "pm4_constant_block.inc"\n#include "render_capture.inc"'))
from prepare_geometry_hash import patch as geometry_hash
put('geometria.cpp',geometry_hash((SDK/'src/x360/deko/geometria.cpp').read_text()))
put('include/rex/x360/deko/render.h',frame_batch.header((OUT/'include/rex/x360/deko/render.h').read_text()))
put('dibujos.cpp',frame_batch.draws((OUT/'dibujos.cpp').read_text()))
put('destinos.cpp',frame_batch.destinos((OUT/'destinos.cpp').read_text()))
put('ufc3_gpu.cpp',frame_batch.gpu((OUT/'ufc3_gpu.cpp').read_text()))
import prepare_packed_vertices as packed_vertices
put('include/rex/x360/deko/render.h',packed_vertices.header((OUT/'include/rex/x360/deko/render.h').read_text()))
put('dibujos.cpp',packed_vertices.draws((OUT/'dibujos.cpp').read_text()))
put('destinos.cpp',packed_vertices.destinos((OUT/'destinos.cpp').read_text()))
put('destinos.cpp',(OUT/'destinos.cpp').read_text().replace('#include "render_capture.inc"','#include "render_capture.inc"\nextern "C" void Ufc3RequestFightSample();').replace('  const uint64_t dibujos = dibujados_ - informe_dibujos_;','  const uint64_t dibujos = dibujados_ - informe_dibujos_;\n  if(double(dibujos)/fotogramas>=800.0)Ufc3RequestFightSample();'))
put('dibujos.cpp',(OUT/'dibujos.cpp').read_text().replace('[performance] instanced 3D audience disabled (VS201 + PS182/428)','[performance] audience disabled (VS201 + PS182/428/349/264); additive and non-additive lightmap variants'))
import prepare_async_render as async_render
put('ufc3_gpu.cpp',async_render.gpu((OUT/'ufc3_gpu.cpp').read_text()))
put('presentador_switch.cpp',async_render.presenter((OUT/'presentador_switch.cpp').read_text()))
import prepare_fps_counter
put('destinos.cpp',prepare_fps_counter.destinos((OUT/'destinos.cpp').read_text()))
import prepare_display_controls
put('presentador_switch.cpp',prepare_display_controls.presenter((OUT/'presentador_switch.cpp').read_text()))
put('destinos.cpp',prepare_display_controls.destinos((OUT/'destinos.cpp').read_text()))
put('include/rex/x360/deko/render.h',(OUT/'include/rex/x360/deko/render.h').read_text().replace('void VolcarPaso(const ImagenDk& origen, uint32_t base);','void VolcarPaso(const ImagenDk& origen, uint32_t base, bool final = false);'))
import prepare_material_capture
put('dibujos.cpp',prepare_material_capture.draws((OUT/'dibujos.cpp').read_text()))
import prepare_render_cost
put('dibujos.cpp',prepare_render_cost.draws((OUT/'dibujos.cpp').read_text()))
put('destinos.cpp',prepare_render_cost.destinos((OUT/'destinos.cpp').read_text()))
put('ufc3_gpu.cpp',prepare_render_cost.gpu((OUT/'ufc3_gpu.cpp').read_text()))
import prepare_readback_pool
put('include/rex/x360/deko/render.h',prepare_readback_pool.header((OUT/'include/rex/x360/deko/render.h').read_text()))
put('destinos.cpp',prepare_readback_pool.destinos((OUT/'destinos.cpp').read_text()))
import prepare_npc_inputs
put('dibujos.cpp',prepare_npc_inputs.draws((OUT/'dibujos.cpp').read_text()))

import prepare_cpu_draw_cache
put("include/rex/x360/deko/render.h",prepare_cpu_draw_cache.header((OUT/"include/rex/x360/deko/render.h").read_text()))
put("dibujos.cpp",prepare_cpu_draw_cache.draws((OUT/"dibujos.cpp").read_text()))

put("destinos.cpp",prepare_cpu_draw_cache.destinos((OUT/"destinos.cpp").read_text()))
import prepare_fsr_refinement
put("include/rex/x360/deko/render.h",prepare_fsr_refinement.header((OUT/"include/rex/x360/deko/render.h").read_text()))
put("destinos.cpp",prepare_fsr_refinement.destinos((OUT/"destinos.cpp").read_text()))

import prepare_fsr_metrics
put("include/rex/x360/deko/render.h",prepare_fsr_metrics.header((OUT/"include/rex/x360/deko/render.h").read_text()))
put("destinos.cpp",prepare_fsr_metrics.destinos((OUT/"destinos.cpp").read_text()))
import prepare_gpu_detail
put("include/rex/x360/deko/render.h",prepare_gpu_detail.header((OUT/"include/rex/x360/deko/render.h").read_text()))
put("dibujos.cpp",prepare_gpu_detail.draws((OUT/"dibujos.cpp").read_text()))
put("destinos.cpp",prepare_gpu_detail.destinos((OUT/"destinos.cpp").read_text()))
put("ufc3_gpu.cpp",prepare_gpu_detail.gpu((OUT/"ufc3_gpu.cpp").read_text()))

import prepare_uniform_alpha
put("include/rex/x360/deko/render.h",prepare_uniform_alpha.header((OUT/"include/rex/x360/deko/render.h").read_text()))
put("dibujos.cpp",prepare_uniform_alpha.draws((OUT/"dibujos.cpp").read_text()))
put("destinos.cpp",prepare_uniform_alpha.destinos((OUT/"destinos.cpp").read_text()))

import prepare_fsr_direct
put("destinos.cpp",prepare_fsr_direct.destinos((OUT/"destinos.cpp").read_text()))

import prepare_resolve_lifetime
put("include/rex/x360/deko/render.h",prepare_resolve_lifetime.header((OUT/"include/rex/x360/deko/render.h").read_text()))
put("destinos.cpp",prepare_resolve_lifetime.destinos((OUT/"destinos.cpp").read_text()))

import prepare_resolve_fetch
put("include/rex/x360/deko/render.h",prepare_resolve_fetch.header((OUT/"include/rex/x360/deko/render.h").read_text()))
put("destinos.cpp",prepare_resolve_fetch.destinos((OUT/"destinos.cpp").read_text()))
put("texturas.cpp",prepare_resolve_fetch.textures((OUT/"texturas.cpp").read_text()))

import prepare_capture_objects
put("include/rex/x360/deko/render.h",prepare_capture_objects.header((OUT/"include/rex/x360/deko/render.h").read_text()))
put("dibujos.cpp",prepare_capture_objects.draws((OUT/"dibujos.cpp").read_text()))
put("destinos.cpp",prepare_capture_objects.destinos((OUT/"destinos.cpp").read_text()))
put("dibujos.cpp",(OUT/"dibujos.cpp").read_text().replace('"capturas-0.150"','ufc3::gpu::capture::SessionFolder()'))

import prepare_vertex_texture_fetch
put("dibujos.cpp",prepare_vertex_texture_fetch.draws((OUT/"dibujos.cpp").read_text()))

import prepare_performance_measurements
put("ufc3_gpu.cpp",prepare_performance_measurements.gpu((OUT/"ufc3_gpu.cpp").read_text()))
put("destinos.cpp",prepare_performance_measurements.destinos((OUT/"destinos.cpp").read_text()))
put("texturas.cpp",prepare_performance_measurements.textures((OUT/"texturas.cpp").read_text()))

import prepare_fixed_state_cache
put("include/rex/x360/deko/render.h",prepare_fixed_state_cache.header((OUT/"include/rex/x360/deko/render.h").read_text()))
put("dibujos.cpp",prepare_fixed_state_cache.draws((OUT/"dibujos.cpp").read_text()))
put("destinos.cpp",prepare_fixed_state_cache.destinos((OUT/"destinos.cpp").read_text()))

import prepare_copy_shader_work
put("include/rex/x360/deko/render.h",prepare_copy_shader_work.header((OUT/"include/rex/x360/deko/render.h").read_text()))
put("destinos.cpp",prepare_copy_shader_work.destinos((OUT/"destinos.cpp").read_text()))
put("ufc3_gpu.cpp",prepare_copy_shader_work.gpu((OUT/"ufc3_gpu.cpp").read_text()))

import prepare_queue_policy
prepare_queue_policy.write(ROOT)

import prepare_preview_clip
put("include/rex/x360/deko/render.h",prepare_preview_clip.header((OUT/"include/rex/x360/deko/render.h").read_text()))
put("dibujos.cpp",prepare_preview_clip.draws((OUT/"dibujos.cpp").read_text()))
