"""Event-driven producer/consumer presentation; preserve native queue ordering.

The PM4 decoder already runs off the UI thread. Do not queue pointers into guest
memory on another worker: its fence writes allow the title to reuse those bytes.
"""
from prepare_material_formats import once

def gpu(t):
    a=t.index('  int VblankLoop() {');b=t.index('  int RingLoop()',a)
    block=once(t[a:b],'      rex::thread::Sleep(std::chrono::milliseconds(1));', '''      const auto remaining=next-Clock::now();
      if(remaining>Clock::duration::zero())
        rex::thread::Sleep(std::chrono::ceil<std::chrono::microseconds>(remaining));''')
    t=t[:a]+block+t[b:]
    t=once(t,'#include "render_capture.inc"','#include "render_capture.inc"\n#include "async_present.inc"\n#include "idle_paint.inc"')
    t=once(t,'    active_.store(true);', '''    async_present_ = !std::filesystem::exists("sdmc:/switch/ufc3/async_render_off.flag");
    REXLOG_INFO("[async-render] {}: PM4 producer / main-thread display consumer; event wake; guest video remains 60Hz; no simulation-rate override", async_present_?"ON":"legacy fallback");
    active_.store(true);''')
    t=once(t,'  void Paint() { if (presenter_) presenter_->PaintFromUIThread(false); }', '''  void Paint() {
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
  }''')
    t=once(t,'    ring_cv_.notify_all();','    ring_cv_.notify_all();\n    frame_ready_.Stop();')
    t=once(t,'          if (swaps_<=8)', '          if (published && async_present_) frame_ready_.Publish();\n          if (swaps_<=8)')
    t=once(t,'    const double seconds = std::chrono::duration<double>(now - last_report_).count();', '''    // Original engine timing block:82748C20 sets it,82748D38 halves it,
    //82748DC8 restores it. Diagnostic only; these values are not tick counts.
    const uint8_t* timing=memory_->TranslateVirtual<const uint8_t*>(0x833C80B8u);
    auto timing_float=[&](unsigned offset){const uint32_t bits=rex::memory::load_and_swap<uint32_t>(timing+offset);float v;std::memcpy(&v,&bits,4);return v;};
    REXLOG_INFO("[engine-timing] target-Hz={} nominal-frame-ms={:.3f} step-scale={:.3f} inverse-scale={:.3f}; original block, not measured simulation rate",
      rex::memory::load_and_swap<uint32_t>(timing+8),timing_float(32),timing_float(56),timing_float(60));
    const auto power_stats=idle_paint_.TakeStats();
    REXLOG_INFO("[display-power] fresh={} idle-recovery={} duplicate-paints-skipped={}; wait timeout20ms; fresh frames never skipped",power_stats.fresh,power_stats.idle,power_stats.skipped);
    const auto async_stats = frame_ready_.TakeStats();
    REXLOG_INFO("[async-render] published={} display-wakes={} mean-wake-us={:.1f}; mailbox may coalesce pictures; swaps are not simulation ticks", async_stats.published,async_stats.consumed,async_stats.consumed?double(async_stats.wake_ns)/async_stats.consumed/1000.0:0.0);
    const double seconds = std::chrono::duration<double>(now - last_report_).count();''')
    return once(t,'  std::atomic<uint64_t> vblanks_{0};','  std::atomic<uint64_t> vblanks_{0};\n  FrameReady frame_ready_;\n  IdlePaintGate idle_paint_;\n  bool async_present_ = false;')

def presenter(t):
    # A mailbox slot being free on the CPU does not mean its last scan-out has
    # finished on the GPU. Protect reuse with the actual consumer fence.
    t=once(t,'    ImagenSalida& s = salidas_[mailbox_index];', '''    ImagenSalida& s = salidas_[mailbox_index];
    std::lock_guard<std::mutex> slot_lock(s.mutex);
    if (s.read_pending) {
      while (dkFenceWait(&s.last_read, 2'000'000'000ll) != DkResult_Success)
        proveedor_.dispositivo().ComprobarCola("async output slot reuse");
      s.read_pending = false;
    }''')
    t=once(t,'    // The mailbox does not give the refresher this image again', '''    std::unique_lock<std::mutex> slot_lock;
    if (indice != UINT32_MAX) slot_lock = std::unique_lock<std::mutex>(salidas_[indice].mutex);
    // The mailbox does not give the refresher this image again''')
    # Only the scan-out method, not initialization or capture command buffers.
    a=t.index('  PaintResult PaintAndPresentImpl(')
    head,paint=t[:a],t[a:]
    paint=once(paint,'    nucleo_.TerminarTrabajo();', '''    if (indice != UINT32_MAX && salidas_[indice].memoria) {
      dkCmdBufSignalFence(c, &salidas_[indice].last_read, true);
      salidas_[indice].read_pending = true;
    }
    nucleo_.TerminarTrabajo();''')
    paint=once(paint,'    return PaintResult::kPresented;', '''    // Release only after the commands using this image have been submitted.
    if (slot_lock.owns_lock()) slot_lock.unlock();
    return PaintResult::kPresented;''')
    t=head+paint
    return once(t,'  struct ImagenSalida {','  struct ImagenSalida {\n    std::mutex mutex;\n    DkFence last_read{};\n    bool read_pending = false;')
