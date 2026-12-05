// Observations only; never releases guest events or manufactures audio frames.
#include <atomic>
#include <switch.h>
namespace {
thread_local bool observing_audio_callback=false;
std::atomic<uint64_t> audio_begin_tick{0},audio_submit_tick{0},audio_begins{0},audio_ends{0};
std::atomic<const char*> audio_last_import{"none"};
std::atomic<uint32_t> audio_last_lr{0},audio_last_r3{0},audio_last_r4{0};
}
extern "C" void Ufc3AudioCallbackState(bool begin) {
    observing_audio_callback=begin;
    if(begin){audio_begin_tick.store(armGetSystemTick());audio_begins.fetch_add(1);}
    else audio_ends.fetch_add(1);
}
extern "C" void Ufc3AudioObserveImport(const char* name,uint32_t lr,uint32_t r3,uint32_t r4) {
    if(!observing_audio_callback)return;
    audio_last_lr.store(lr);audio_last_r3.store(r3);audio_last_r4.store(r4);
    audio_last_import.store(name,std::memory_order_release);
}
extern "C" void Ufc3AudioSubmitted() { audio_submit_tick.store(armGetSystemTick(),std::memory_order_relaxed); }
extern "C" void Ufc3ReportAudioHealth() {
    static uint64_t next=0;
    const auto now=armGetSystemTick();if(now<next)return;
    next=now+armNsToTicks(10000000000ull);
    const auto started=audio_begin_tick.load(),submitted=audio_submit_tick.load();
    const auto begins=audio_begins.load(),ends=audio_ends.load();
    if(!started || !submitted || now-submitted<armNsToTicks(5000000000ull))return;
    REXLOG_WARN("[audio-health] submission stopped {:.1f}s; callbacks entered={} returned={}; last callback age {:.1f}s; last observed import={} LR={:08X} r3={:08X} r4={:08X}",
        double(armTicksToNs(now-submitted))/1e9,begins,ends,double(armTicksToNs(now-started))/1e9,
        audio_last_import.load(std::memory_order_acquire),audio_last_lr.load(),audio_last_r3.load(),audio_last_r4.load());
}
