/**
 ******************************************************************************
 * Xenia : Xbox 360 Emulator Research Project                                 *
 ******************************************************************************
 * Copyright 2022 Ben Vanik. All rights reserved.                             *
 * Released under the BSD license - see LICENSE in the root for more details. *
 ******************************************************************************
 *
 * @modified    Tom Clay, 2026 - Adapted for ReXGlue runtime
 */

#include <rex/chrono/chrono.h>
#include <rex/chrono/clock.h>
#include <rex/logging.h>
#include <rex/system/xthread.h>
#include <rex/system/xtimer.h>

namespace rex::thread { bool CancelNativeTimerWithState(Timer*, uint32_t*); }
namespace rex::system {
namespace { thread_local uint32_t last_switch_timer_cancel_state=0; }
X_STATUS CancelSwitchTimerWithState(XTimer* timer,uint32_t* output) {
  const auto result=timer->Cancel();
  if(XSUCCEEDED(result)&&output)*output=last_switch_timer_cancel_state;
  return result;
}


XTimer::XTimer(KernelState* kernel_state) : XObject(kernel_state, kObjectType) {}

XTimer::~XTimer() { if(timer_)Cancel(); }

void XTimer::Initialize(uint32_t timer_type) {
  assert_false(timer_);
  switch (timer_type) {
    case 0:  // NotificationTimer
      timer_ = rex::thread::Timer::CreateManualResetTimer();
      break;
    case 1:  // SynchronizationTimer
      timer_ = rex::thread::Timer::CreateSynchronizationTimer();
      break;
    default:
      assert_always();
      break;
  }
  assert_not_null(timer_);
}

X_STATUS XTimer::SetTimer(int64_t due_time, uint32_t period_ms, uint32_t routine,
                          uint32_t routine_arg, bool resume) {
  using rex::chrono::WinSystemClock;
  using rex::chrono::XSystemClock;
  // Caller is checking for STATUS_TIMER_RESUME_IGNORED.
  // Horizon cannot wake suspended hardware; still arm the timer and return
  // the informational resume-ignored result after successful programming.

  period_ms = chrono::Clock::ScaleGuestDurationMillis(period_ms);
  WinSystemClock::time_point due_tp;
  if (due_time < 0) {
    // Any timer implementation uses absolute times eventually, convert as early
    // as possible for increased accuracy
    auto after = rex::chrono::hundrednanoseconds(-due_time);
    due_tp = std::chrono::clock_cast<WinSystemClock>(XSystemClock::now() + after);
  } else {
    due_tp = std::chrono::clock_cast<WinSystemClock>(XSystemClock::from_file_time(due_time));
  }

  // The queued callback owns the creator until cancellation/dispatch finishes.
  // Capture values rather than this: rearming cannot retarget an old callback.
  std::function<void()> callback;
  if(routine){
    auto creator=retain_object(XThread::GetCurrentThread());
    callback=[creator=std::move(creator),routine,routine_arg]() {
      const uint64_t time=rex::chrono::Clock::QueryGuestSystemTime();
      creator->EnqueueApc(routine,routine_arg,uint32_t(time),uint32_t(time>>32));
    };
  }

  bool result;
  if (!period_ms) {
    result = timer_->SetOnceAt(due_tp, std::move(callback));
  } else {
    result =
        timer_->SetRepeatingAt(due_tp, std::chrono::milliseconds(period_ms), std::move(callback));
  }

  return result ? (resume?X_STATUS_TIMER_RESUME_IGNORED:X_STATUS_SUCCESS) : X_STATUS_UNSUCCESSFUL;
}

X_STATUS XTimer::Cancel() {
  return rex::thread::CancelNativeTimerWithState(timer_.get(),&last_switch_timer_cancel_state) ? X_STATUS_SUCCESS : X_STATUS_UNSUCCESSFUL;
}

}  // namespace rex::system
