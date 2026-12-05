#pragma once
#include <chrono>
#include <condition_variable>
#include <cstdint>
#include <mutex>

namespace ufc3::gpu {
// One pending notification, not a queue of stale pictures. The Presenter owns
// the three images; this object carries no guest pointers or GPU resources.
class FrameReady {
 public:
  enum class Result { Ready, Timeout, Stopped };
  void Publish() {
    std::lock_guard<std::mutex> lock(mutex_);
    if (stopped_) return;
    ++published_;
    if (!pending_) {
      pending_ = true;
      first_ready_ = Clock::now();
      cv_.notify_one();
    }
  }
  Result Wait() {
    std::unique_lock<std::mutex> lock(mutex_);
    // A bounded idle wake also services surface recovery and applet exit.
    cv_.wait_for(lock, std::chrono::milliseconds(20), [&] { return pending_ || stopped_; });
    if (stopped_) return Result::Stopped;
    if (pending_) {
      ++consumed_;
      wake_ns_ += uint64_t(std::chrono::duration_cast<std::chrono::nanoseconds>(Clock::now()-first_ready_).count());
      pending_ = false;
      return Result::Ready;
    }
    return Result::Timeout;
  }
  void Stop() {
    std::lock_guard<std::mutex> lock(mutex_);
    stopped_ = true;
    cv_.notify_all();
  }
  struct Stats { uint64_t published, consumed, wake_ns; };
  Stats TakeStats() {
    std::lock_guard<std::mutex> lock(mutex_);
    Stats s{published_, consumed_, wake_ns_};
    published_=consumed_=wake_ns_=0;
    return s;
  }
 private:
  using Clock = std::chrono::steady_clock;
  std::mutex mutex_;
  std::condition_variable cv_;
  Clock::time_point first_ready_{};
  bool pending_=false, stopped_=false;
  uint64_t published_=0, consumed_=0, wake_ns_=0;
};
}
