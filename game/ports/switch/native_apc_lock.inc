// Native queue threads have no guest PCR. Share the real APC lock word with
// guest callers, using a reserved non-PCR owner and no guest IRQL mutation.
#include <rex/thread/atomic.h>
namespace rex::thread { void MaybeYield(); }
namespace ufc3::nx {
inline void LockNativeApc(volatile uint32_t* owner) {
    while(!rex::thread::atomic_cas(0u,UINT32_MAX,owner))rex::thread::MaybeYield();
}
inline void UnlockNativeApc(volatile uint32_t* owner) {
    rex::thread::atomic_store_release(0u,owner);
}
}
