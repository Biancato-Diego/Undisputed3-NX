#include "audio_switch.h"
#include "audio_delivery.inc"
#include <rex/audio/conversion.h>
#include <rex/audio/downmix.h>
#include <rex/logging.h>
#include <rex/audio/flags.h>
#include <algorithm>
#include <cstring>

REXCVAR_DEFINE_BOOL(audio_mute, false, "Audio", "Mute audio output");

namespace ufc3::nx {
Audio::Audio(rex::memory::Memory* memory, rex::thread::Semaphore* semaphore)
    : AudioDriver(memory), semaphore_(semaphore) {}
Audio::~Audio() { Shutdown(); }
bool Audio::Initialize() {
    if (device_) return true;
    if (!semaphore_ || SDL_InitSubSystem(SDL_INIT_AUDIO) != 0) return false;
    sdl_initialized_ = true;
    SDL_AudioSpec desired{};
    desired.freq = 48000;
    desired.format = AUDIO_F32LSB;
    desired.channels = 2;
    desired.samples = 1024;
    desired.callback = Callback;
    desired.userdata = this;
    // No format changes allowed: SDL2 converts to the device's native format.
    device_ = SDL_OpenAudioDevice(nullptr, 0, &desired, nullptr, 0);
    if (!device_) { Shutdown(); return false; }
    {
        std::lock_guard<std::mutex> lock(mutex_);
        closing_ = false;
        stereo_offset_ = sizeof(stereo_);
        stats_start_=std::chrono::steady_clock::now();last_submit_=stats_start_;
        submitted_=consumed_=missing_samples_=0;largest_gap_ms_=0;
    }
    audio_delivery::Start(this);
    SDL_PauseAudioDevice(device_, 0);
    return true;
}
void Audio::Shutdown() {
    {
        std::lock_guard<std::mutex> lock(mutex_);
        closing_ = true;
    }
    space_.notify_all();
    if (device_) { SDL_CloseAudioDevice(device_); device_ = 0; }
    audio_delivery::Stop(this);
    if (sdl_initialized_) { SDL_QuitSubSystem(SDL_INIT_AUDIO); sdl_initialized_ = false; }
    std::lock_guard<std::mutex> lock(mutex_);
    frames_.clear();
    stereo_offset_ = sizeof(stereo_);
}
void Audio::SubmitFrame(uint32_t samples_ptr) {
    Frame frame;
    // Guest floats are kept big-endian until the SDK's conversion step.
    std::memcpy(frame.data(), memory_->TranslateVirtual<float*>(samples_ptr), sizeof(frame));
    std::unique_lock<std::mutex> lock(mutex_);
    space_.wait(lock, [&] { return closing_ || frames_.size() < 64; });
    if (closing_) return;
    const auto now=std::chrono::steady_clock::now();
    largest_gap_ms_=std::max(largest_gap_ms_,std::chrono::duration<double,std::milli>(now-last_submit_).count());
    last_submit_=now;frames_.push_back(std::move(frame));++submitted_;
    const double seconds=std::chrono::duration<double>(now-stats_start_).count();
    if (seconds>=5.0) {
        const auto submitted=submitted_,consumed=consumed_,missing=missing_samples_,queued=uint64_t(frames_.size());
        const double gap=largest_gap_ms_;
        submitted_=consumed_=missing_samples_=0;largest_gap_ms_=0;stats_start_=now;
        lock.unlock();
        REXLOG_INFO("[audio] {:.1f}s: submitted {} consumed {} missing samples {} queue {} max producer gap {:.1f}ms",seconds,submitted,consumed,missing,queued,gap);
        if(audio_delivery::owner.load()==this){const auto delivery=audio_delivery::counters.Take();
            REXLOG_INFO("[audio-delivery] callbacks={} late={} max-gap-ms={:.2f} max-render-ms={:.2f}; callback timing, separate from PCM starvation",delivery.callbacks,delivery.late,double(delivery.max_gap_ns)/1e6,double(delivery.max_work_ns)/1e6);
        }
    }
}
void Audio::Callback(void* userdata, Uint8* output, int length) {
    static_cast<Audio*>(userdata)->Render(output, length);
}
void Audio::Render(Uint8* output, int length) {
    if (length <= 0) return;
    audio_delivery::Scope delivery(this,uint64_t(length));
    Uint8* const beginning=output;const int requested=length;int credits=0;
    // Preserve partial guest frames if a backend callback has a different size.
    while (length > 0) {
        if (stereo_offset_ == sizeof(stereo_)) {
            Frame frame;
            {
                std::lock_guard<std::mutex> lock(mutex_);
                if (closing_) { std::memset(output,0,length);break; }
                if (frames_.empty()) { missing_samples_+=uint64_t(length)/(2*sizeof(float));std::memset(output,0,length);break; }
                ++consumed_;
                frame = std::move(frames_.front());
                frames_.pop_front();
            }
            space_.notify_one();
            if (REXCVAR_GET(audio_mute)) stereo_.fill(0);
            else rex::audio::conversion::sequential_6_BE_to_interleaved_2_LE(
                stereo_.data(), frame.data(), kSamples, rex::audio::GetStereoFold(),
                rex::audio::GetOutputGain());
            // Return exactly one credit per consumed frame. The callback consumes
            // several 256-sample frames; publish those credits once per callback.
            ++credits;
            stereo_offset_ = 0;
        }
        const size_t bytes = std::min(size_t(length), sizeof(stereo_) - stereo_offset_);
        std::memcpy(output, reinterpret_cast<const Uint8*>(stereo_.data()) + stereo_offset_, bytes);
        stereo_offset_ += bytes;
        output += bytes;
        length -= static_cast<int>(bytes);
    }
    if(credits&&!semaphore_->Release(credits,nullptr))std::memset(beginning,0,requested);
}
} // namespace ufc3::nx
