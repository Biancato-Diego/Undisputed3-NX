#pragma once
#include "alias_arena_switch.h"
#include "guest_layout.h"
#include <mutex>

namespace ufc3::nx {
// Sparse commit layer for the SDK's nine-view layout. It deliberately exposes
// RW commit only; RO, write-watch and decommit are not silently approximated.
class GuestMemory {
public:
    explicit GuestMemory(size_t backing_budget = 1024ull * 1024 * 1024) : arena_(backing_budget) {}
    bool Initialize();
    bool Commit(uint64_t guest_address, size_t size);
    bool CommitPhysical(uint32_t physical_address, size_t size);
    bool Shutdown();
    uint8_t* base() const { std::lock_guard<std::mutex> lock(mutex_); return arena_.base(); }
    size_t committed_bytes() const { std::lock_guard<std::mutex> lock(mutex_); return arena_.committed_bytes(); }
    Result last_result() const { std::lock_guard<std::mutex> lock(mutex_); return result_; }
    const char* stage() const { std::lock_guard<std::mutex> lock(mutex_); return stage_; }
private:
    bool CommitCanonical(MemoryRange range);
    bool Fail(const char* stage, Result result, bool poison = false);
    AliasArena arena_;
    mutable std::mutex mutex_;
    std::vector<MemoryRange> committed_;
    bool poisoned_ = false;
    Result result_ = 0;
    const char* stage_ = "not initialized";
};
} // namespace ufc3::nx
