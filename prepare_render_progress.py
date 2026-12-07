"""Keep renderer services runnable under load and expose real draw milestones."""
def patch_compiler(text):
    text=text.replace('constexpr int kPrioridad = 0x3B;', 'constexpr int kPrioridad = 0x2D;  // service above time-sliced guest workers')
    text=text.replace('#include <mutex>', '#include <mutex>\n#include <chrono>\n#include <atomic>',1)
    anchor='      uam::Result r = uam::compile(etapa, tarea.glsl.c_str());'
    assert text.count(anchor)==1
    text=text.replace(anchor,'''      static std::atomic<uint32_t> count{0};
      const uint32_t id=++count;
      const uint64_t started=AhoraNs();
      if (id<=32) { Registro("[dk] compile start #%u stage=%u bytes=%zu",id,unsigned(tarea.etapa),tarea.glsl.size()); VaciarRegistro(); }
''' + anchor + '''
      if (id<=32 || !r.ok) { Registro("[dk] compile done #%u ok=%u ms=%.1f DKSH=%zu",id,unsigned(r.ok),double(AhoraNs()-started)/1e6,r.dksh.size()); VaciarRegistro(); }''')
    anchor='  return futuro.get();'
    assert text.count(anchor)==1
    text=text.replace('#include <future>','#include <future>\n#include "compiler_wait.inc"')
    text=text.replace(anchor,'''  using namespace ufc3::gpu::compiler_wait;
  for(unsigned polls=1;futuro.wait_for(std::chrono::seconds(kPollSeconds))!=std::future_status::ready;++polls) {
    Registro("[dk] shader compile pending %u seconds (stage=%u)",polls*kPollSeconds,unsigned(etapa));
    VaciarRegistro();
    if(Expired(polls)) Fatal("[dk] shader compiler timed out after 120 seconds (stage=%u)",unsigned(etapa));
  }
''' + anchor)
    return text

def patch_gpu_render_progress(text):
    text=text.replace('#include "ufc3_gpu.h"','#include "ufc3_gpu.h"\n#include <rex/ui/deko3d/compilador.h>',1)
    text=text.replace('  bool EnsureRenderer() {','  #include "render_service_checks.inc"\n\n  bool EnsureRenderer() {',1)
    anchor='''    active_.store(true);
    last_report_ = Clock::now();'''
    assert text.count(anchor)==1
    text=text.replace(anchor,'''    REXLOG_INFO("[gpu] warming the real renderer before title workers start");
    if (!EnsureRenderer()) return false;
    if (!VerifyCompilerUnderLoad()) return false;
    REXLOG_INFO("[gpu] renderer resources and internal shaders ready before title resume");
''' + anchor)
    text=text.replace('presenter_->PaintFromUIThread(true);', 'presenter_->PaintFromUIThread(false);')
    anchor='''        if (!EnsureRenderer()) break;
        // A copy-mode draw is a resolve and/or a clear.'''
    assert text.count(anchor)==1
    text=text.replace(anchor,'''        if (draws_<=16) REXLOG_INFO("[gpu] title DRAW #{} opcode={:02X} initiator={:08X} mode={} copy={} VS={} PS={}",
            draws_,opcode,initiator,Register(rex::graphics::XE_GPU_REG_RB_MODECONTROL)&7,
            rex::x360::EsCopia(registers_.data()),vs_ ? int(vs_->numero) : -1,ps_ ? int(ps_->numero) : -1);
''' + anchor)
    anchor='''          destinos_->Presentar(presenter_.get(), rex::x360::LeerTexturaSwap(registers_.data()), 1280, 720);'''
    assert text.count(anchor)==1
    text=text.replace(anchor,'''          const auto swap=rex::x360::LeerTexturaSwap(registers_.data());
          const uint32_t visible_w=(swap.dword[2]&0x1FFFu)+1u;
          const uint32_t visible_h=((swap.dword[2]>>13)&0x1FFFu)+1u;
          const bool published=destinos_->Presentar(presenter_.get(),swap,visible_w,visible_h);
          if (swaps_<=8) REXLOG_INFO("[gpu] title SWAP #{}: guest frontbuffer published={}",swaps_,published);''')
    return text

def patch_presenter_progress(text):
    anchor='''    cadena_.Presentar(imagen);
    return PaintResult::kPresented;'''
    assert text.count(anchor)==1
    text=text.replace(anchor,'''    cadena_.Presentar(imagen);
    if (indice!=UINT32_MAX && salidas_[indice].memoria) {
      static uint32_t displayed=0;
      if (++displayed<=8) REXLOG_INFO("[gpu] display presented guest image #{} ({}x{}, version {})",
          displayed,salidas_[indice].ancho,salidas_[indice].alto,salidas_[indice].version);
    }
    return PaintResult::kPresented;''')
    return text

def patch_driver_initializer(text):
    text=text.replace('#include "bootstrap_packets.inc"','#include "bootstrap_packets.inc"\n#include "driver_initializer.inc"',1)
    text=text.replace('  bool cargada = false;','  bool cargada = false;\n  bool driver_initializer_reported = false;',1)
    anchor='  const auto bootstrap_id=bootstrap::Find(vertices,microcodigo);'
    assert text.count(anchor)==1
    text=text.replace(anchor,'''  if (vertices && driver_init::Matches(microcodigo)) {
    if (!d.driver_initializer_reported) {
      d.driver_initializer_reported=true;
      REXLOG_INFO("[shaders] known captured driver initializer: 24 words, position.w only; not a drawable vertex shader");
    }
    return nullptr;
  }
''' + anchor)
    return text
