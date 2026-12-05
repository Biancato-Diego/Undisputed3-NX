// Exercise the actual Presenter lifecycle without taking the console's NWindow.
// Only the backend paint/connection hooks are test doubles; the state machine,
// mailbox and windowless invalidation use the same implementation as deko3d.
#include <rex/ui/presenter.h>
#include <rex/cvar.h>
#include <rex/logging.h>

REXCVAR_DECLARE(bool, host_present_from_non_ui_thread);
namespace rex::x360 {bool VerifyUfc3IntegerVertexFormats();}
namespace ufc3::gpu {
namespace {
class ProbeSurface final : public rex::ui::Surface {
 public:
  TypeIndex GetType() const override { return static_cast<TypeIndex>(5); }
  uint32_t width = 1280, height = 720;
 protected:
  bool GetSizeImpl(uint32_t& w, uint32_t& h) const override { w = width; h = height; return true; }
};
class ProbePresenter final : public rex::ui::Presenter {
 public:
  ProbePresenter() : Presenter(nullptr) {}
  bool Initialize() { return InitializeCommonSurfaceIndependent(); }
  rex::ui::Surface::TypeFlags GetSupportedSurfaceTypes() const override { return 1u << 5; }
  bool CaptureGuestOutput(rex::ui::RawImage&) override { return false; }
  unsigned connects = 0, disconnects = 0, paints = 0, refreshes = 0;
  bool invalidate_next_paint = false, saw_active_image = false;
 protected:
  SurfacePaintConnectResult ConnectOrReconnectPaintingToSurfaceFromUIThread(
      rex::ui::Surface&, uint32_t, uint32_t, bool, bool& implicit_vsync) override {
    ++connects; implicit_vsync = false; return SurfacePaintConnectResult::kSuccess;
  }
  void DisconnectPaintingFromSurfaceFromUIThreadImpl() override { ++disconnects; }
  bool RefreshGuestOutputImpl(uint32_t, uint32_t, uint32_t,
      std::function<bool(GuestOutputRefreshContext&)> refresher, bool& is_8bpc) override {
    struct Context final : GuestOutputRefreshContext {
      explicit Context(bool& value) : GuestOutputRefreshContext(value) {}
    } context(is_8bpc);
    ++refreshes; return refresher(context);
  }
  PaintResult PaintAndPresentImpl(bool) override {
    ++paints;
    if (invalidate_next_paint) {
      invalidate_next_paint = false;
      return PaintResult::kNotPresentedConnectionOutdated;
    }
    uint32_t index; GuestOutputProperties properties;
    const auto lock = ConsumeGuestOutput(index, &properties, nullptr);
    saw_active_image = index != UINT32_MAX && properties.IsActive();
    return PaintResult::kPresented;
  }
};
}
bool VerifyStandalonePresenter() {
  const bool previous = REXCVAR_GET(host_present_from_non_ui_thread);
  REXCVAR_SET(host_present_from_non_ui_thread, false);
  bool okay = true;
  {
    ProbeSurface first, second;
    ProbePresenter presenter;
    okay = presenter.Initialize();
    presenter.SetWindowSurfaceFromUIThread(nullptr, &first);
    presenter.SetWindowSurfaceFromUIThread(nullptr, &first);
    okay = presenter.connects == 1 && okay;
    presenter.PaintFromUIThread(true);
    okay = presenter.paints == 1 && !presenter.saw_active_image && okay;
    const auto refresh = [&] {
      return presenter.RefreshGuestOutput(320, 180, 16, 9, [](auto& context) {
        context.SetIs8bpc(true); return true;
      });
    };
    okay = refresh() && presenter.paints == 1 && okay;
    presenter.PaintFromUIThread();
    okay = presenter.paints == 2 && presenter.saw_active_image && okay;
    presenter.invalidate_next_paint = true;
    okay = refresh() && okay;
    presenter.PaintFromUIThread(true);
    presenter.PaintFromUIThread(true);
    okay = presenter.connects == 2 && presenter.paints == 4 && okay;
    first.width = 0;
    presenter.OnSurfaceResizeFromUIThread();
    presenter.PaintFromUIThread(true);
    okay = presenter.disconnects == 1 && presenter.paints == 4 && okay;
    first.width = 640; first.height = 480;
    presenter.OnSurfaceResizeFromUIThread();
    presenter.PaintFromUIThread(true);
    okay = presenter.connects == 3 && presenter.paints == 5 && okay;
    presenter.SetWindowSurfaceFromUIThread(nullptr, &second);
    presenter.PaintFromUIThread(true);
    okay = presenter.connects == 4 && presenter.disconnects == 2 && presenter.paints == 6 && okay;
    okay = !presenter.RefreshGuestOutput(0, 0, 16, 9, {}) && okay;
    presenter.PaintFromUIThread(true);
    okay = !presenter.saw_active_image && okay;
    presenter.SetWindowSurfaceFromUIThread(nullptr, nullptr);
    const auto paints = presenter.paints;
    presenter.PaintFromUIThread(true);
    okay = presenter.disconnects == 3 && presenter.paints == paints && okay;
  }
  REXCVAR_SET(host_present_from_non_ui_thread, previous);
  okay=rex::x360::VerifyUfc3IntegerVertexFormats()&&okay;
  REXLOG_INFO("Standalone Presenter lifecycle / no desktop Window / mailbox refresh / recovery / resize / detach: {}", okay ? "PASS" : "FAIL");
  return okay;
}
}
