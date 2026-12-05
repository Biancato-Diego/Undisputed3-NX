#pragma once
#include <cstdint>
namespace rex::thread {
class Thread;
enum class GuestSuspendResult { kSuccess, kLimitExceeded, kTerminating, kUnavailable };
// Update the native and guest counts in one transaction. A self-suspending
// thread publishes its count before releasing locks and going to sleep.
uint32_t ReadGuestSuspendCount(const uint8_t* guest_count);
GuestSuspendResult ChangeGuestThreadSuspend(Thread*,bool resume,uint8_t* guest_count,uint32_t* previous);
}
