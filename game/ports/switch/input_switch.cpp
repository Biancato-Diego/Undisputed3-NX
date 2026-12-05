#include "input_switch.h"
#include <algorithm>
#include <cstring>

namespace ufc3::nx {
using namespace rex::input;
Input::Input() {
    padConfigureInput(4, HidNpadStyleSet_NpadStandard);
    padInitializeDefault(&pads_[0]);
    for (unsigned i = 1; i < pads_.size(); ++i)
        padInitializeWithMask(&pads_[i], 1ull << i);
}

bool Input::Poll(unsigned player, X_INPUT_STATE& state) {
    std::lock_guard<std::mutex> lock(mutex_);
    state = {};
    if (player >= pads_.size()) return false;
    auto& pad = pads_[player];
    padUpdate(&pad);
    if (!padIsConnected(&pad)) { connected_[player] = false; return false; }
    const auto held = padGetButtons(&pad);
    uint16_t buttons = 0;
    const auto map = [&](u64 nx, uint16_t xbox) { if (held & nx) buttons |= xbox; };
    // Match physical positions to Xbox prompts: south=A, east=B, west=X, north=Y.
    map(HidNpadButton_B, X_INPUT_GAMEPAD_A);
    map(HidNpadButton_A, X_INPUT_GAMEPAD_B);
    map(HidNpadButton_Y, X_INPUT_GAMEPAD_X);
    map(HidNpadButton_X, X_INPUT_GAMEPAD_Y);
    map(HidNpadButton_Plus, X_INPUT_GAMEPAD_START);
    map(HidNpadButton_Minus, X_INPUT_GAMEPAD_BACK);
    map(HidNpadButton_StickL, X_INPUT_GAMEPAD_LEFT_THUMB);
    map(HidNpadButton_StickR, X_INPUT_GAMEPAD_RIGHT_THUMB);
    map(HidNpadButton_L, X_INPUT_GAMEPAD_LEFT_SHOULDER);
    map(HidNpadButton_R, X_INPUT_GAMEPAD_RIGHT_SHOULDER);
    map(HidNpadButton_Up, X_INPUT_GAMEPAD_DPAD_UP);
    map(HidNpadButton_Down, X_INPUT_GAMEPAD_DPAD_DOWN);
    map(HidNpadButton_Left, X_INPUT_GAMEPAD_DPAD_LEFT);
    map(HidNpadButton_Right, X_INPUT_GAMEPAD_DPAD_RIGHT);
    auto& gamepad = state.gamepad;
    gamepad.buttons = buttons;
    gamepad.left_trigger = (held & HidNpadButton_ZL) ? 255 : 0;
    gamepad.right_trigger = (held & HidNpadButton_ZR) ? 255 : 0;
    const auto left = padGetStickPos(&pad, 0), right = padGetStickPos(&pad, 1);
    const auto axis = [](s32 v) { return static_cast<int16_t>(std::clamp(v, -32768, 32767)); };
    gamepad.thumb_lx = axis(left.x); gamepad.thumb_ly = axis(left.y);
    gamepad.thumb_rx = axis(right.x); gamepad.thumb_ry = axis(right.y);
    const bool changed = !connected_[player] ||
        std::memcmp(&gamepad, &last_[player].gamepad, sizeof(gamepad)) != 0;
    state.packet_number = static_cast<uint32_t>(last_[player].packet_number) + (changed ? 1u : 0u);
    last_[player] = state;
    connected_[player] = true;
    return true;
}
} // namespace ufc3::nx
