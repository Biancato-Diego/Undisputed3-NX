#pragma once
#include <switch.h>
#include <rex/input/input.h>
#include <array>
#include <mutex>

namespace ufc3::nx {
// Produces the real big-endian Xbox state layout consumed by ReXGlue.
// InputSystem integration remains pending until the Horizon runtime is linked.
class Input {
public:
    Input();
    bool Poll(unsigned player, rex::input::X_INPUT_STATE& state);
private:
    std::mutex mutex_;
    std::array<PadState, 4> pads_{};
    std::array<rex::input::X_INPUT_STATE, 4> last_{};
    std::array<bool, 4> connected_{};
};
} // namespace ufc3::nx
