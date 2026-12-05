uint32_t ReadGuestSuspendCount(const uint8_t* guest_count) {
    std::lock_guard lock(Sync().mutex);
    return *guest_count;
}
GuestSuspendResult ChangeGuestThreadSuspend(Thread* thread,bool resume,uint8_t* guest_count,uint32_t* previous) {
    auto state=Of(thread);
    if (!state || state->kind!=Kind::Thread || !guest_count) return GuestSuspendResult::kUnavailable;
    if (resume) {
        std::lock_guard lock(Sync().mutex);
        if (!state->native || state->closed || state->exited) return GuestSuspendResult::kTerminating;
        const uint32_t old=state->suspended;
        if (old==1) {
            Result rc=0;
            if (!state->started) rc=threadStart(state->native);
            else if (state->kernel_paused) rc=threadResume(state->native);
            if (R_FAILED(rc)) return GuestSuspendResult::kUnavailable;
            state->started=true;state->kernel_paused=false;
        }
        if (old) --state->suspended;
        *guest_count=uint8_t(state->suspended);
        if (previous) *previous=old;
        Dispatch();
        return GuestSuspendResult::kSuccess;
    }
    auto& caller=Current();
    // Take the kernel region before pausing a peer so it cannot be stopped
    // while holding the SDK's object-table/critical-region lock.
    auto global=global_critical_region::AcquireDirect();
    std::unique_lock lock(Sync().mutex);
    if (!state->native || state->closed || state->exited) return GuestSuspendResult::kTerminating;
    constexpr uint32_t maximum=127; // NT MAXIMUM_SUSPEND_COUNT (MAXCHAR).
    const uint32_t old=state->suspended;
    if (old>=maximum) return GuestSuspendResult::kLimitExceeded;
    const bool self=state->id==caller.id;
    if (!self && !old && state->started) {
        if (!envIsSyscallHinted(0x32) || R_FAILED(threadPause(state->native))) return GuestSuspendResult::kUnavailable;
        state->kernel_paused=true;
    }
    ++state->suspended;
    *guest_count=uint8_t(state->suspended);
    if (previous) *previous=old;
    if (self) {
        // No SDK/global lock may remain held while another thread resumes us.
        global.unlock();
        Sync().changed.wait(lock,[&]{return !state->suspended || state->exited;});
        if (state->exited) return GuestSuspendResult::kTerminating;
        // Resume already published the final guest count; do not write a
        // stale previous+1 value after waking up.
    }
    return GuestSuspendResult::kSuccess;
}
