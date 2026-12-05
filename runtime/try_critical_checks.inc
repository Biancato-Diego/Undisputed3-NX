struct CriticalLayout {
    X_DISPATCH_HEADER header;
    int32_t lock_count;
    rex::be<int32_t> recursion;
    rex::be<uint32_t> owner;
};
static_assert(sizeof(CriticalLayout) == 28);
bool VerifyTryCriticalSection(PPCContext& ctx, uint8_t* base, unsigned index) {
    auto& state = *active_test;
    auto* memory = rex::Runtime::instance()->memory();
    const PPCContext saved = ctx;
    const uint32_t self = XThread::GetCurrentThread()->guest_object();
    const uint32_t scratch = memory->SystemHeapAlloc(64, 16);
    if (!scratch) Stop("try-critical scratch");
    memory->Fill(scratch, 64, 0xA5);
    const uint32_t address = scratch + 16;
    auto* local = memory->TranslateVirtual<CriticalLayout*>(address);
    const auto invoke = [&](const char* name, uint32_t pointer) {
        ctx.r3.u32 = pointer; InvokeTitleImport(name, ctx, base); return ctx.r3.u32;
    };
    bool okay = true;
    for (uint32_t spin : {0u, 256u, 1024u}) {
        ctx.r3.u32 = address; ctx.r4.u32 = spin;
        InvokeTitleImport("RtlInitializeCriticalSectionAndSpinCount", ctx, base);
        okay = ctx.r3.u32 == X_STATUS_SUCCESS && local->header.absolute == spin / 256 &&
            local->lock_count == -1 && int32_t(local->recursion) == 0 && uint32_t(local->owner) == 0 && okay;
        okay = invoke("RtlTryEnterCriticalSection", address) == 1 &&
            local->lock_count == 0 && int32_t(local->recursion) == 1 && uint32_t(local->owner) == self && okay;
        okay = invoke("RtlTryEnterCriticalSection", address) == 1 &&
            local->lock_count == 1 && int32_t(local->recursion) == 2 && okay;
        invoke("RtlEnterCriticalSection", address);
        okay = local->lock_count == 2 && int32_t(local->recursion) == 3 && okay;
        for (int depth = 2; depth >= 0; --depth) {
            invoke("RtlLeaveCriticalSection", address);
            okay = local->lock_count == depth - 1 && int32_t(local->recursion) == depth &&
                uint32_t(local->owner) == (depth ? self : 0) && okay;
        }
    }
    auto* shared = memory->TranslateVirtual<CriticalLayout*>(state.critical_section);
    if (index == 0) {
        invoke("RtlEnterCriticalSection", state.critical_section);
        invoke("RtlEnterCriticalSection", state.critical_section);
        state.try_held->Set(); Await(state.try_failed.get());
        okay = shared->lock_count == 1 && int32_t(shared->recursion) == 2 && uint32_t(shared->owner) == self && okay;
        invoke("RtlLeaveCriticalSection", state.critical_section);
        invoke("RtlLeaveCriticalSection", state.critical_section);
        state.try_released->Set(); Await(state.try_acquired.get());
        okay = shared->lock_count == -1 && int32_t(shared->recursion) == 0 && uint32_t(shared->owner) == 0 && okay;
    } else {
        Await(state.try_held.get());
        std::array<uint8_t, sizeof(CriticalLayout)> snapshot{};
        std::memcpy(snapshot.data(), shared, snapshot.size());
        // Owner cannot release until this call has returned. A blocking
        // implementation therefore times out visibly at Await, never passes.
        okay = invoke("RtlTryEnterCriticalSection", state.critical_section) == 0 &&
            std::memcmp(snapshot.data(), shared, snapshot.size()) == 0 && okay;
        state.try_failed->Set(); Await(state.try_released.get());
        okay = invoke("RtlTryEnterCriticalSection", state.critical_section) == 1 &&
            uint32_t(shared->owner) == self && okay;
        okay = invoke("RtlTryEnterCriticalSection", state.critical_section) == 1 && okay;
        invoke("RtlLeaveCriticalSection", state.critical_section);
        invoke("RtlLeaveCriticalSection", state.critical_section);
        state.try_acquired->Set();
    }
    state.try_ready[index]->Set(); Await(state.try_ready[1 - index].get());
    auto* bytes = memory->TranslateVirtual(scratch);
    for (unsigned i = 0; i < 64; ++i)
        if (i < 16 || i >= 44) okay = bytes[i] == 0xA5 && okay;
    okay = ctx.r1.u64 == saved.r1.u64 && ctx.r13.u64 == saved.r13.u64 && ctx.lr == saved.lr && okay;
    ctx = saved; memory->SystemHeapFree(scratch);
    REXLOG_INFO("Bound critical-section group / try without blocking / recursive ownership / failed try preserves memory / cross-thread handoff / spin initialization / canaries: {} (worker {})", okay ? "PASS" : "FAIL", index);
    return okay;
}
