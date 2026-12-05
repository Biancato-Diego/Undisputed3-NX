#pragma once
#include <algorithm>
#include <cstdint>
#include <optional>
#include <vector>

namespace ufc3::nx::detail {
struct DpcWork {
  uint32_t address, owner, routine, context, arg1, arg2;
  uint32_t cpu = 0;
};
struct RemovedDpc {
  DpcWork work;
  uint32_t previous = 0, next = 0;
};
// External synchronization is required. Each PCR lane preserves FIFO order;
// membership is global, so two CPUs cannot enqueue the same object twice.
class DpcQueue {
 public:
  bool Contains(uint32_t address) const {
    return std::any_of(work_.begin(), work_.end(), [=](auto& w) { return w.address == address; });
  }
  uint32_t Tail(uint32_t owner) const {
    for (auto i = work_.rbegin(); i != work_.rend(); ++i) if (i->owner == owner) return i->address;
    return 0;
  }
  bool Insert(DpcWork work) {
    if (Contains(work.address)) return false;
    work_.push_back(work);
    return true;
  }
  std::optional<RemovedDpc> Remove(uint32_t address) {
    auto i = std::find_if(work_.begin(), work_.end(), [=](auto& w) { return w.address == address; });
    if (i == work_.end()) return {};
    RemovedDpc result{*i};
    for (auto p = i; p != work_.begin();) {
      --p;
      if (p->owner == i->owner) { result.previous = p->address; break; }
    }
    for (auto p = i + 1; p != work_.end(); ++p)
      if (p->owner == i->owner) { result.next = p->address; break; }
    work_.erase(i);
    return result;
  }
  std::optional<RemovedDpc> Take(uint32_t owner) {
    for (auto& w : work_) if (w.owner == owner) return Remove(w.address);
    return {};
  }
 private:
  std::vector<DpcWork> work_;
};
}
