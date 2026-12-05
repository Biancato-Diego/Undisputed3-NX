#include <rex/hook.h>
#include <rex/kernel/xboxkrnl/private.h>
#include <rex/system/xtypes.h>

namespace rex::kernel::xboxkrnl {
X_STATUS xeExGetXConfigSetting(uint16_t category, uint16_t setting, void* buffer,
                               uint16_t buffer_size, uint16_t* required_size);

u32 XAudioGetSpeakerConfig_entry(mapped_u32 output) {
    const uint32_t address = output.guest_address();
    constexpr uint32_t size = sizeof(uint32_t);
    auto* heap = REX_KERNEL_MEMORY()->LookupHeap(address);
    if (!address || (address & (size - 1)) || address > UINT32_MAX - (size - 1) || !heap ||
        heap->QueryRangeAccess(address, address + size - 1) != memory::PageAccess::kReadWrite)
        return X_ERROR_BAD_ARGUMENTS;

    // Keep the XAudio query and the virtual console's XConfig settings in sync.
    constexpr uint16_t user_category = 3;
    constexpr uint16_t audio_flags_setting = 0xB;
    const auto result = xeExGetXConfigSetting(user_category, audio_flags_setting,
                                             output.host_address(), size, nullptr);
    return result == X_STATUS_SUCCESS ? X_ERROR_SUCCESS : X_E_FAIL;
}
}

REX_EXPORT(__imp__XAudioGetSpeakerConfig, rex::kernel::xboxkrnl::XAudioGetSpeakerConfig_entry)
