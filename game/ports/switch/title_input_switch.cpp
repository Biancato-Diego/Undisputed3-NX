#include <switch.h>
#include "graphics/overlay_state.inc"
#include <chrono>
#include <rex/hook.h>
#include <rex/logging.h>
#include <rex/kernel/xam/private.h>
#include <rex/input/input.h>
#include <rex/system/xtypes.h>
#include <rex/ui/virtual_key.h>
#include <algorithm>
#include <array>
#include <cstring>
#include <mutex>

namespace {
using namespace rex::input;
using rex::ui::VirtualKey;
constexpr uint32_t kAnyUserFlag = 1u << 30;
struct Binding {
    uint64_t nx;
    uint16_t xbox;
    VirtualKey key;
};
// Preserve physical button positions between Xbox and Switch controllers.
constexpr Binding kBindings[] = {
    {HidNpadButton_B, X_INPUT_GAMEPAD_A, VirtualKey::kXInputPadA},
    {HidNpadButton_A, X_INPUT_GAMEPAD_B, VirtualKey::kXInputPadB},
    {HidNpadButton_Y, X_INPUT_GAMEPAD_X, VirtualKey::kXInputPadX},
    {HidNpadButton_X, X_INPUT_GAMEPAD_Y, VirtualKey::kXInputPadY},
    {HidNpadButton_Up, X_INPUT_GAMEPAD_DPAD_UP, VirtualKey::kXInputPadDpadUp},
    {HidNpadButton_Down, X_INPUT_GAMEPAD_DPAD_DOWN, VirtualKey::kXInputPadDpadDown},
    {HidNpadButton_Left, X_INPUT_GAMEPAD_DPAD_LEFT, VirtualKey::kXInputPadDpadLeft},
    {HidNpadButton_Right, X_INPUT_GAMEPAD_DPAD_RIGHT, VirtualKey::kXInputPadDpadRight},
    {HidNpadButton_Plus, X_INPUT_GAMEPAD_START, VirtualKey::kXInputPadStart},
    {HidNpadButton_Minus, X_INPUT_GAMEPAD_BACK, VirtualKey::kXInputPadBack},
    {HidNpadButton_StickL, X_INPUT_GAMEPAD_LEFT_THUMB, VirtualKey::kXInputPadLThumbPress},
    {HidNpadButton_StickR, X_INPUT_GAMEPAD_RIGHT_THUMB, VirtualKey::kXInputPadRThumbPress},
    {HidNpadButton_L, X_INPUT_GAMEPAD_LEFT_SHOULDER, VirtualKey::kXInputPadLShoulder},
    {HidNpadButton_R, X_INPUT_GAMEPAD_RIGHT_SHOULDER, VirtualKey::kXInputPadRShoulder},
    {HidNpadButton_ZL, 0, VirtualKey::kXInputPadLTrigger},
    {HidNpadButton_ZR, 0, VirtualKey::kXInputPadRTrigger},
};
constexpr uint16_t MappedButtons(uint64_t buttons) {
    uint16_t result = 0;
    for (const auto& binding : kBindings)
        if (buttons & binding.nx) result |= binding.xbox;
    return result;
}
static_assert(MappedButtons(HidNpadButton_B | HidNpadButton_Y | HidNpadButton_Left) ==
              (X_INPUT_GAMEPAD_A | X_INPUT_GAMEPAD_X | X_INPUT_GAMEPAD_DPAD_LEFT));
static_assert(MappedButtons(HidNpadButton_Plus) == X_INPUT_GAMEPAD_START);
static_assert(MappedButtons(HidNpadButton_Minus) == X_INPUT_GAMEPAD_BACK);
struct Slot {
    PadState pad{};
    X_INPUT_GAMEPAD gamepad{};
    uint32_t packet = 0;
    uint64_t buttons = 0;
    bool connected = false;
    HidNpadIdType id{};
    uint32_t style = 0;
    std::array<X_INPUT_KEYSTROKE, 32> keys{};
    size_t head = 0;
    size_t count = 0;
    std::array<HidVibrationDeviceHandle, 2> motors{};
    bool motors_ready = false;

    void push(VirtualKey key, bool down, unsigned player) {
        if (count == keys.size()) {
            head = (head + 1) % keys.size();
            --count;
        }
        auto& event = keys[(head + count++) % keys.size()];
        event = {};
        event.virtual_key = static_cast<uint16_t>(key);
        event.flags = down ? X_INPUT_KEYSTROKE_KEYDOWN : X_INPUT_KEYSTROKE_KEYUP;
        event.user_index = player;
    }
    X_INPUT_KEYSTROKE pop() {
        const auto result = keys[head];
        head = (head + 1) % keys.size();
        --count;
        return result;
    }
};
std::array<Slot, 4> slots;
std::mutex input_mutex;
ufc3::gpu::overlay::Input overlay_input;
static_assert(HidNpadButton_Minus==ufc3::gpu::overlay::kMinus && HidNpadButton_ZL==ufc3::gpu::overlay::kZL && HidNpadButton_ZR==ufc3::gpu::overlay::kZR);
static_assert(HidNpadButton_Up==ufc3::gpu::overlay::kUp && HidNpadButton_Down==ufc3::gpu::overlay::kDown && HidNpadButton_Left==ufc3::gpu::overlay::kLeft && HidNpadButton_Right==ufc3::gpu::overlay::kRight);
bool initialized = false;

bool GamepadRequested(uint32_t flags) {
    return !(flags & 0xFF) || (flags & X_INPUT_FLAG_GAMEPAD);
}
bool AnyPlayer(uint32_t user, uint32_t flags) {
    return (user & 0xFF) == 0xFF || (flags & kAnyUserFlag);
}
int16_t Axis(int value) {
    return static_cast<int16_t>(std::clamp(value, -32768, 32767));
}
void Refresh(unsigned player) {
    auto& slot = slots[player];
    padUpdate(&slot.pad);
    const auto id = padIsHandheld(&slot.pad) ? HidNpadIdType_Handheld :
        static_cast<HidNpadIdType>(HidNpadIdType_No1 + player);
    const auto style = hidGetNpadStyleSet(id) & HidNpadStyleSet_NpadFullCtrl;
    const bool connected = padIsConnected(&slot.pad) && style;
    if (connected != slot.connected || id != slot.id || style != slot.style) {
        slot.head = slot.count = 0;
        slot.buttons = 0;
        slot.motors_ready = false;
    }
    uint64_t buttons = connected ? padGetButtons(&slot.pad) : 0;
    bool overlay_blocked=ufc3::gpu::overlay::visible.load();
    if(player==0){
        const auto ms=std::chrono::duration_cast<std::chrono::milliseconds>(std::chrono::steady_clock::now().time_since_epoch()).count();
        overlay_blocked=overlay_input.Poll(buttons,uint64_t(ms));
        static ufc3::gpu::preferences::Values previous_settings{};
        static int previous_resolution=-1;
        const auto settings=ufc3::gpu::overlay::Settings();
        const int resolution=ufc3::gpu::video::Requested540()?540:720;
        if(settings!=previous_settings||resolution!=previous_resolution){
            previous_settings=settings;previous_resolution=resolution;
            REXLOG_INFO("[graphics-settings] requested={} profile={} crowd={} edge-aa={} fxaa={} bilinear={} fsr={} textures={} queued={} fps-hud={} vsync={} frameskip={} fsr-diagnostic={} auto-fps={}",resolution,settings[0],settings[1],settings[2],settings[3],settings[4],settings[5],settings[6],settings[7],settings[8],settings[9],settings[10],settings[11],settings[12]);
        }
    }
    if(overlay_blocked){buttons=0;slot.head=slot.count=0;}

    X_INPUT_GAMEPAD current{};
    if (connected && !overlay_blocked) {
        const auto left = padGetStickPos(&slot.pad, 0);
        const auto right = padGetStickPos(&slot.pad, 1);
        current.buttons = MappedButtons(buttons);
        current.left_trigger = buttons & HidNpadButton_ZL ? 255 : 0;
        current.right_trigger = buttons & HidNpadButton_ZR ? 255 : 0;
        current.thumb_lx = Axis(left.x); current.thumb_ly = Axis(left.y);
        current.thumb_rx = Axis(right.x); current.thumb_ry = Axis(right.y);
        for (const auto& binding : kBindings)
            if ((buttons ^ slot.buttons) & binding.nx)
                slot.push(binding.key, (buttons & binding.nx) != 0, player);
    }
    if (connected != slot.connected || (connected &&
        (id != slot.id || style != slot.style || std::memcmp(&slot.gamepad, &current, sizeof(current)))))
        ++slot.packet;
    slot.connected = connected;
    slot.gamepad = current;
    slot.buttons = buttons;
    slot.id = id;
    slot.style = style;
}
Slot* Select(uint32_t user, uint32_t flags, bool pending_key = false) {
    if (!initialized || !GamepadRequested(flags)) return nullptr;
    if (!AnyPlayer(user, flags)) {
        if (user >= slots.size()) return nullptr;
        Refresh(user);
        return slots[user].connected ? &slots[user] : nullptr;
    }
    Slot* first = nullptr;
    for (unsigned i = 0; i < slots.size(); ++i) {
        Refresh(i);
        if (!slots[i].connected) continue;
        if (!first) first = &slots[i];
        if (!pending_key || slots[i].count) return &slots[i];
    }
    return first;
}
bool InitializeMotors(Slot& slot) {
    if (!slot.motors_ready) {
        // The configured styles each expose two vibration devices.
        const auto style = static_cast<HidNpadStyleTag>(slot.style & (0u - slot.style));
        slot.motors_ready = R_SUCCEEDED(hidInitializeVibrationDevices(
            slot.motors.data(), slot.motors.size(), slot.id, style));
    }
    return slot.motors_ready;
}
}

namespace ufc3::nx {
void InitializeTitleInput() {
    std::lock_guard lock(input_mutex);
    padConfigureInput(static_cast<uint32_t>(slots.size()), HidNpadStyleSet_NpadFullCtrl);
    padInitializeDefault(&slots[0].pad);
    for (unsigned player = 1; player < slots.size(); ++player)
        padInitializeWithMask(&slots[player].pad, uint64_t{1} << (HidNpadIdType_No1 + player));
    initialized = true;
}
}

namespace rex::kernel::xam {
i32 XamUserGetDeviceContext_entry(u32 user, u32 flags, mapped_u32 output) {
    const uint32_t address = output.guest_address();
    auto* heap = address && address <= UINT32_MAX - 3 ? REX_KERNEL_MEMORY()->LookupHeap(address) : nullptr;
    if (!heap || heap->QueryRangeAccess(address, address + 3) != rex::memory::PageAccess::kReadWrite) return X_E_INVALIDARG;
    *output = 0;
    if (user != 0 && (uint32_t(user) & 0xFF) != 0xFF) return X_E_DEVICE_NOT_CONNECTED;
    std::lock_guard lock(input_mutex);
    return Select(0, 0) ? X_E_SUCCESS : X_E_DEVICE_NOT_CONNECTED;
}
u32 XamInputGetCapabilities_entry(u32 user, u32 flags, ppc_ptr_t<X_INPUT_CAPABILITIES> output) {
    if (!output) return X_ERROR_BAD_ARGUMENTS;
    std::lock_guard lock(input_mutex);
    auto* slot = Select(user, flags);
    if (!slot) return X_ERROR_DEVICE_NOT_CONNECTED;
    *output = {};
    output->type = output->sub_type = XINPUT_DEVTYPE_GAMEPAD;
    for (const auto& binding : kBindings)
        output->gamepad.buttons = uint16_t(output->gamepad.buttons) | binding.xbox;
    output->gamepad.left_trigger = output->gamepad.right_trigger = 255;
    output->gamepad.thumb_lx = output->gamepad.thumb_ly = 32767;
    output->gamepad.thumb_rx = output->gamepad.thumb_ry = 32767;
    if (InitializeMotors(*slot)) {
        output->flags = X_INPUT_CAPS_FFB_SUPPORTED;
        output->vibration.left_motor_speed = output->vibration.right_motor_speed = 65535;
    }
    return X_ERROR_SUCCESS;
}
u32 XamInputGetState_entry(u32 user, u32 flags, ppc_ptr_t<X_INPUT_STATE> output) {
    std::lock_guard lock(input_mutex);
    auto* slot = Select(user, flags);
    if (!slot) return X_ERROR_DEVICE_NOT_CONNECTED;
    if (output) {
        output->packet_number = slot->packet;
        output->gamepad = slot->gamepad;
    }
    return X_ERROR_SUCCESS;
}
u32 XamInputSetState_entry(u32 user, u32, ppc_ptr_t<X_INPUT_VIBRATION> vibration) {
    if (!vibration) return X_ERROR_BAD_ARGUMENTS;
    std::lock_guard lock(input_mutex);
    auto* slot = Select(user, 0);
    if (!slot) return X_ERROR_DEVICE_NOT_CONNECTED;
    if (!InitializeMotors(*slot)) return X_ERROR_FUNCTION_FAILED;
    const float left = uint16_t(vibration->left_motor_speed) / 65535.0f;
    const float right = uint16_t(vibration->right_motor_speed) / 65535.0f;
    const HidVibrationValue values[] = {{left, 160.0f, 0.0f, 320.0f}, {0.0f, 160.0f, right, 320.0f}};
    return R_SUCCEEDED(hidSendVibrationValues(slot->motors.data(), values, 2)) ?
        X_ERROR_SUCCESS : X_ERROR_FUNCTION_FAILED;
}
u32 XamInputGetKeystrokeEx_entry(mapped_u32 user, u32 flags, ppc_ptr_t<X_INPUT_KEYSTROKE> output) {
    if (!user || !output) return X_ERROR_BAD_ARGUMENTS;
    std::lock_guard lock(input_mutex);
    auto* slot = Select(uint32_t(*user), flags, true);
    if (!slot) return X_ERROR_DEVICE_NOT_CONNECTED;
    if (!slot->count) return X_ERROR_EMPTY;
    *output = slot->pop();
    *user = output->user_index;
    return X_ERROR_SUCCESS;
}
}

REX_EXPORT(__imp__XamInputGetCapabilities, rex::kernel::xam::XamInputGetCapabilities_entry)
REX_EXPORT(__imp__XamUserGetDeviceContext, rex::kernel::xam::XamUserGetDeviceContext_entry)
REX_EXPORT(__imp__XamInputGetState, rex::kernel::xam::XamInputGetState_entry)
REX_EXPORT(__imp__XamInputSetState, rex::kernel::xam::XamInputSetState_entry)
REX_EXPORT(__imp__XamInputGetKeystrokeEx, rex::kernel::xam::XamInputGetKeystrokeEx_entry)
