// Root-fiber identity used by XThread even when the title never switches
// fibers. Child-fiber Create/SwitchTo remain undefined until their native
// context-switch implementation is integrated; no switch is simulated.
#include <rex/thread/fiber.h>
namespace rex::thread {
thread_local Fiber* Fiber::tls_current_ = nullptr;
Fiber* Fiber::ConvertCurrentThread() {
    if (!tls_current_) tls_current_ = new Fiber();
    return tls_current_;
}
void Fiber::Destroy() {
    if (tls_current_ == this) tls_current_ = nullptr;
    delete this;
}
}
