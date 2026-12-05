#pragma once
#include <rex/ui/surface.h>
#include <switch.h>
namespace rex::ui {
// Extends the enum numerically without changing the existing Surface ABI.
inline constexpr auto kViNWindowType = static_cast<Surface::TypeIndex>(5);
inline constexpr Surface::TypeFlags kViNWindowFlag = 1u << 5;
class ViNWindowSurface final : public Surface {
 public:
  explicit ViNWindowSurface(NWindow* window) : window_(window) {}
  TypeIndex GetType() const override { return kViNWindowType; }
  NWindow* window() const { return window_; }
 protected:
  bool GetSizeImpl(uint32_t& width, uint32_t& height) const override {
    width = 1280; height = 720; return window_ != nullptr;
  }
 private: NWindow* window_;
};
}
