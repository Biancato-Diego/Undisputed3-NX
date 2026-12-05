#pragma once
#include <SDL2/SDL.h>
#include <rex/audio/audio_driver.h>
#include <rex/thread.h>
#include <array>
#include <condition_variable>
#include <deque>
#include <mutex>
#include <chrono>

namespace ufc3::nx {
// Uses the installed SDL2 Horizon backend. XMA decoding remains in ReXGlue.
class Audio final : public rex::audio::AudioDriver {
public:
    Audio(rex::memory::Memory* memory, rex::thread::Semaphore* semaphore);
    ~Audio() override;
    bool Initialize();
    void Shutdown();
    void SubmitFrame(uint32_t samples_ptr) override;
private:
    static void Callback(void* userdata, Uint8* output, int length);
    void Render(Uint8* output, int length);
    static constexpr size_t kSamples = 256;
    using Frame = std::array<float, kSamples * 6>;
    rex::thread::Semaphore* semaphore_;
    SDL_AudioDeviceID device_ = 0;
    bool sdl_initialized_ = false;
    bool closing_ = true;
    std::mutex mutex_;
    std::condition_variable space_;
    std::deque<Frame> frames_;
    std::array<float, kSamples * 2> stereo_{};
    size_t stereo_offset_ = sizeof(stereo_);
    std::chrono::steady_clock::time_point stats_start_{},last_submit_{};
    uint64_t submitted_=0,consumed_=0,missing_samples_=0;
    double largest_gap_ms_=0;

};
} // namespace ufc3::nx
