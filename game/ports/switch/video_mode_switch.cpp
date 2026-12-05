#include "recomp_support.h"
#include "../../generated/default/ufc3_pch.h"
#include <rex/hook.h>
#include <rex/system/xvideo.h>
#include "graphics/video_config.inc"
#include "graphics/internal_canvas.inc"
#include "graphics/guest_present_interval.inc"
#include "graphics/frame_pacing.inc"
#include <chrono>
#include <mutex>
#include <thread>

extern "C" [[gnu::noinline]] void Ufc3WaitForFrameLimit(uint32_t engine_hz){
    static std::mutex mutex;
    static ufc3::gpu::pacing::Limiter60 limiter;
    // Serialize producer Present calls only; no GPU or title locks are held here.
    std::lock_guard<std::mutex> lock(mutex);
    const uint32_t selected=ufc3::gpu::pacing::SelectHz(ufc3::gpu::overlay::auto_fps.load()?engine_hz:60);
    static uint32_t reported=0;
    if(reported!=selected){reported=selected;REXLOG_INFO("[frame-cap] selected={} original-target={} auto={}; original simulation step retained",selected,engine_hz,ufc3::gpu::overlay::auto_fps.load());}
    ufc3::gpu::overlay::active_fps_target.store(selected);
    const auto now=[](){return uint64_t(std::chrono::duration_cast<std::chrono::nanoseconds>(std::chrono::steady_clock::now().time_since_epoch()).count());};
    for(uint64_t delay=limiter.Step(now(),selected);delay;delay=limiter.Step(now(),selected))
        std::this_thread::sleep_for(std::chrono::nanoseconds(delay));
}

REX_EXTERN(__imp__sub_82376BB8);
REX_EXTERN(__imp__sub_8237BD60);
// This is the title's D3D interval, distinct from the Switch compositor's.
// Raw game hooks must not use the kernel-import gate.
extern "C" REX_FUNC(sub_82376BB8) {
    const uint64_t original=ctx.r4.u64;
    ufc3::gpu::guest_present::Remember(ctx.r3.u32,uint32_t(original));
    const uint32_t effective=ufc3::gpu::guest_present::Select(uint32_t(original),ufc3::gpu::overlay::vsync.load());
    ctx.r4.u64=effective;
    __imp__sub_82376BB8(ctx,base);
    ctx.r4.u64=original;
    REXLOG_INFO("[guest-present] requested={:08X} effective={:08X}; original interval only; no fence bypass",uint32_t(original),effective);
}
extern "C" REX_FUNC(sub_8237BD60) {
    const uint32_t engine_hz=ufc3::gpu::guest_present::Read(base+0x833C80C0u);
    Ufc3WaitForFrameLimit(engine_hz);
    if(ufc3::gpu::guest_present::Apply(base,ctx.r3.u32,ufc3::gpu::overlay::vsync.load()))
        REXLOG_INFO("[guest-present] menu sync={} requested={:08X}; applied before original Present",ufc3::gpu::overlay::vsync.load(),ufc3::gpu::guest_present::requested.load());
    __imp__sub_8237BD60(ctx,base);
}

REX_EXTERN(__imp__sub_8273AAA8);
REX_EXTERN(__imp__sub_82748AE8);

// These override original game functions, not kernel/XAM imports. The local
// REX_HOOK_RAW macro adds a kernel-import gate and must not wrap these entries.
extern "C" REX_FUNC(sub_8273AAA8) {
    const uint32_t screen=ctx.r3.u32;
    __imp__sub_8273AAA8(ctx,base);
    if(ufc3::gpu::canvas::Query(base+screen,ufc3::gpu::video::Startup540()))
        REXLOG_INFO("[internal-canvas] engine screen/backbuffer request corrected from 1280x720 to 960x540");
}

extern "C" REX_FUNC(sub_82748AE8) {
    const uint32_t mode=ctx.r3.u32;
    __imp__sub_82748AE8(ctx,base);
    constexpr uint32_t viewport=uint32_t(-2093154304-32584);
    if(ufc3::gpu::canvas::Viewport(base+viewport,mode,ufc3::gpu::video::Startup540()))
        REXLOG_INFO("[internal-canvas] engine viewport corrected to 960x540; half-height270; original aspect ratio preserved");
}

namespace rex::kernel::xam {
void XGetVideoMode_entry(ppc_ptr_t<system::X_VIDEO_MODE> mode) {
    if (!mode) return;
    // Request the startup canvas; the native presenter always outputs 720p.
    // This query is independent of presentation and of the Switch panel size.
    *mode = {};
    mode->display_width = ufc3::gpu::video::Width();
    mode->display_height = ufc3::gpu::video::Height();
    mode->is_widescreen = 1;
    mode->is_hi_def = 1;
    mode->refresh_rate = 60.0f;
    mode->video_standard = 1;
    mode->unknown_0x8a = 0x4A;
    mode->unknown_0x01 = 1;
}
}

REX_EXPORT(__imp__XGetVideoMode, rex::kernel::xam::XGetVideoMode_entry)

// Keep default camera rectangles consistent with the selected backbuffer.
// Literal1280x720 pairs only; original custom/split-view sizes are preserved.
#include "graphics/canvas_rectangles.inc"
#include "cpu_bulk_switch.inc"
#include "guest_fence_wait.inc"
#include "cpu_sampling_switch.inc"
