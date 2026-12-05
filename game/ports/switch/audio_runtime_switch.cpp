#include "audio_switch.h"

#include <rex/audio/audio_system.h>
#include <rex/audio/xma/decoder.h>
#include <rex/hook.h>
#include <rex/kernel/xboxkrnl/private.h>
#include <rex/logging.h>
#include <rex/runtime.h>
#include <rex/system/xtypes.h>
#include "audio_health.inc"

namespace ufc3::nx {
namespace {
using rex::X_STATUS;
constexpr uint32_t kAudioClientTag = 0x41550000;
constexpr uint32_t kAudioClientMask = 0xFFFF0000;
constexpr uint32_t kPcmFrameBytes = 256 * 6 * sizeof(float);

class SwitchAudioSystem final : public rex::audio::AudioSystem {
 public:
    explicit SwitchAudioSystem(rex::runtime::FunctionDispatcher* dispatcher) : AudioSystem(dispatcher) {}

    X_STATUS SubmitGuestFrame(uint32_t handle, uint32_t samples) {
        auto lock = global_critical_region_.Acquire();
        const size_t index = handle & ~kAudioClientMask;
        if (!IsClient(handle, index)) return X_STATUS_INVALID_HANDLE;
        SubmitFrame(index, samples);
        Ufc3AudioSubmitted();
        return X_STATUS_SUCCESS;
    }

    X_STATUS UnregisterGuestClient(uint32_t handle) {
        auto lock = global_critical_region_.Acquire();
        const size_t index = handle & ~kAudioClientMask;
        if (!IsClient(handle, index)) return X_STATUS_INVALID_HANDLE;
        UnregisterClient(index);
        return X_STATUS_SUCCESS;
    }

 private:
    bool IsClient(uint32_t handle, size_t index) const {
        return (handle & kAudioClientMask) == kAudioClientTag && index < kMaximumClientCount && clients_[index].in_use;
    }

    X_STATUS CreateDriver(size_t index, rex::thread::Semaphore* semaphore,
                          rex::audio::AudioDriver** driver) override {
        auto audio = std::make_unique<Audio>(memory(), semaphore);
        if (!audio->Initialize()) {
            REXLOG_ERROR("Switch audio device initialization failed for client {}: {}", index, SDL_GetError());
            return X_STATUS_UNSUCCESSFUL;
        }
        REXLOG_INFO("Switch audio device opened for client {}: SDL {} at 48000 Hz stereo", index,
                    SDL_GetCurrentAudioDriver());
        *driver = audio.release();
        return X_STATUS_SUCCESS;
    }

    void DestroyDriver(rex::audio::AudioDriver* driver) override { delete driver; }
};

SwitchAudioSystem* ActiveAudio() {
    auto* runtime = rex::Runtime::instance();
    return runtime ? dynamic_cast<SwitchAudioSystem*>(runtime->audio_system()) : nullptr;
}

bool CheckAudioBuffer(rex::memory::Memory* memory, uint32_t address, uint32_t size, bool writable) {
    if (!address || (address & 3) || address > UINT32_MAX - (size - 1)) return false;
    auto* heap = memory->LookupHeap(address);
    if (!heap) return false;
    const auto access = heap->QueryRangeAccess(address, address + size - 1);
    return writable ? access == rex::memory::PageAccess::kReadWrite : access != rex::memory::PageAccess::kNoAccess;
}
}

std::unique_ptr<rex::system::IAudioSystem> CreateSwitchAudioSystem(rex::runtime::FunctionDispatcher* dispatcher) {
    return std::make_unique<SwitchAudioSystem>(dispatcher);
}

uint32_t MapXmaContextPhysical(uint32_t physical) {
    auto lock = rex::thread::global_critical_region::AcquireDirect();
    auto* audio = ActiveAudio();
    return audio ? audio->xma_decoder()->MapPhysicalContext(physical) : 0;
}
}

namespace rex::kernel::xboxkrnl {
using namespace ufc3::nx;

u32 XAudioRegisterRenderDriverClient_entry(mapped_u32 callback, mapped_u32 output) {
    auto* audio = ActiveAudio();
    if (!audio) return X_E_FAIL;
    if (!CheckAudioBuffer(audio->memory(), callback.guest_address(), 8, false) ||
        !CheckAudioBuffer(audio->memory(), output.guest_address(), 4, true) ||
        !audio->function_dispatcher()->GetFunction(callback[0])) return X_E_INVALIDARG;

    const uint32_t routine = callback[0];
    const uint32_t argument = callback[1];
    // Publish the handle before the SDK worker can enter the guest callback.
    auto lock = rex::thread::global_critical_region::AcquireDirect();
    size_t index = 0;
    const auto status = audio->RegisterClient(routine, argument, &index);
    if (status != X_STATUS_SUCCESS) return X_E_FAIL;
    *output = kAudioClientTag | static_cast<uint32_t>(index);
    REXLOG_INFO("XAudio render client registered: callback={:08X} client={:08X}", routine, uint32_t(*output));
    return X_ERROR_SUCCESS;
}

u32 XAudioUnregisterRenderDriverClient_entry(u32 handle) {
    auto* audio = ActiveAudio();
    if (!audio) return X_E_FAIL;
    return audio->UnregisterGuestClient(handle) == X_STATUS_SUCCESS ? X_ERROR_SUCCESS : X_E_INVALIDARG;
}

u32 XAudioSubmitRenderDriverFrame_entry(u32 handle, mapped_void samples) {
    auto* audio = ActiveAudio();
    if (!audio) return X_E_FAIL;
    if (!CheckAudioBuffer(audio->memory(), samples.guest_address(), kPcmFrameBytes, false)) return X_E_INVALIDARG;
    return audio->SubmitGuestFrame(handle, samples.guest_address()) == X_STATUS_SUCCESS ? X_ERROR_SUCCESS : X_E_INVALIDARG;
}

u32 XAudioGetVoiceCategoryVolume_entry([[maybe_unused]] u32 category, mapped_f32 output) {
    auto* audio = ActiveAudio();
    if (!audio) return X_E_FAIL;
    if (!CheckAudioBuffer(audio->memory(), output.guest_address(), sizeof(float), true)) return X_E_INVALIDARG;
    // The virtual console uses the SDK's default unity category gain. UFC3
    // reads this value before applying its own mix to the submitted PCM.
    *output = 1.0f;
    return X_ERROR_SUCCESS;
}

u32 XMACreateContext_entry(mapped_u32 output) {
    auto* audio = ActiveAudio();
    if (!audio) return X_STATUS_UNSUCCESSFUL;
    if (!CheckAudioBuffer(audio->memory(), output.guest_address(), 4, true)) return X_STATUS_INVALID_PARAMETER;
    auto lock = rex::thread::global_critical_region::AcquireDirect();
    const uint32_t context = audio->xma_decoder()->AllocateContext();
    *output = context;
    return context ? X_STATUS_SUCCESS : X_STATUS_NO_MEMORY;
}

u32 XMAReleaseContext_entry(u32 address) {
    auto* audio = ActiveAudio();
    if (!audio) return X_STATUS_UNSUCCESSFUL;
    auto lock = rex::thread::global_critical_region::AcquireDirect();
    return audio->xma_decoder()->ReleaseContext(address) ? X_STATUS_SUCCESS : X_STATUS_INVALID_PARAMETER;
}
}

REX_EXPORT(__imp__XAudioRegisterRenderDriverClient, rex::kernel::xboxkrnl::XAudioRegisterRenderDriverClient_entry)
REX_EXPORT(__imp__XAudioUnregisterRenderDriverClient, rex::kernel::xboxkrnl::XAudioUnregisterRenderDriverClient_entry)
REX_EXPORT(__imp__XAudioSubmitRenderDriverFrame, rex::kernel::xboxkrnl::XAudioSubmitRenderDriverFrame_entry)
REX_EXPORT(__imp__XAudioGetVoiceCategoryVolume, rex::kernel::xboxkrnl::XAudioGetVoiceCategoryVolume_entry)
REX_EXPORT(__imp__XMACreateContext, rex::kernel::xboxkrnl::XMACreateContext_entry)
REX_EXPORT(__imp__XMAReleaseContext, rex::kernel::xboxkrnl::XMAReleaseContext_entry)
