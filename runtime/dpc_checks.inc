// Included inside the startup probe's anonymous namespace.
struct DpcProbeState {
    uint32_t first, second, lock, owner, context, count = 0, depth = 0;
    bool okay = true;
    uint8_t expected_cpu = 0;
    std::array<uint32_t, 16> order{};
};
thread_local DpcProbeState* dpc_probe = nullptr;
void DpcProbeRoutine(PPCContext& ctx, uint8_t* base) {
    auto& state = *dpc_probe;
    auto* memory = rex::Runtime::instance()->memory();
    auto* pcr = memory->TranslateVirtual<X_KPCR*>(ctx.r13.u32);
    const uint32_t address = ctx.r3.u32, argument = ctx.r5.u32;
    ++state.depth;
    state.okay = state.okay && state.depth == 1 && ctx.r13.u32 == state.owner &&
        pcr->current_irql == IRQL_DISPATCH && !uint32_t(pcr->tls_ptr) &&
        ctx.r4.u32 == state.context && ctx.r6.u32 == 0x55 &&
        (address == state.first || address == state.second) &&
        XThread::GetCurrentThread()->active_cpu() == state.expected_cpu &&
        !RemoveGuestDpc(address);
    auto* object = memory->TranslateVirtual<XDPC*>(address);
    state.okay = !uint32_t(object->list_entry.flink_ptr) &&
        !uint32_t(object->list_entry.blink_ptr) && state.okay;
    if (state.count < state.order.size()) state.order[state.count] = argument;
    ++state.count;
    if (argument == 0x30) {
        const uint32_t before = state.count;
        ctx.r3.u32 = address; ctx.r4.u32 = 0x31; ctx.r5.u32 = 0x55;
        InvokeTitleImport("KeInsertQueueDpc", ctx, base);
        state.okay = ctx.r3.u32 == 1 && state.count == before && state.okay;
        ctx.r3.u32 = address; ctx.r4.u32 = 0xDEAD; ctx.r5.u32 = 0xBEEF;
        InvokeTitleImport("KeInsertQueueDpc", ctx, base);
        state.okay = ctx.r3.u32 == 0 && uint32_t(object->arg1) == 0x31 &&
            uint32_t(object->arg2) == 0x55 && state.count == before && state.okay;
    }
    --state.depth;
    // Deliberately clobber nonvolatile registers; the deferred-call trap must
    // preserve the interrupted caller's complete PPC register context.
    ctx.r20.u64 = 0xBAD020; ctx.r31.u64 = 0xBAD031;
}
void DpcInterruptProbe(PPCContext& ctx, uint8_t* base) {
    auto& state = *dpc_probe;
    const uint32_t before = state.count;
    ctx.r3.u32 = state.first; ctx.r4.u32 = 0x40; ctx.r5.u32 = 0x55;
    InvokeTitleImport("KeInsertQueueDpc", ctx, base);
    state.okay = ctx.r3.u32 == 1 && state.count == before && state.okay;
    ctx.r3.u32 = state.lock;
    InvokeTitleImport("KfAcquireSpinLock", ctx, base);
    const uint32_t previous = ctx.r3.u32;
    ctx.r3.u32 = state.lock; ctx.r4.u32 = previous;
    InvokeTitleImport("KfReleaseSpinLock", ctx, base);
    state.okay = state.count == before && state.okay;
    ctx.r3.u32 = 0xD0C047;
}
bool VerifyDpcImports(PPCContext& ctx, uint8_t* base, unsigned index) {
    auto* runtime = rex::Runtime::instance();
    auto* memory = runtime->memory();
    auto* pcr = memory->TranslateVirtual<X_KPCR*>(ctx.r13.u32);
    const PPCContext saved = ctx;
    const uint8_t old_irql = pcr->current_irql;
    const uint32_t old_tls = pcr->tls_ptr;
    const uint32_t scratch = memory->SystemHeapAlloc(256, 16);
    if (!scratch) Stop("DPC scratch allocation");
    memory->Fill(scratch, 256, 0xA5);
    DpcProbeState state{scratch + 16, scratch + 64, scratch + 112,
                        ctx.r13.u32, 0xD0C00000u | index};
    dpc_probe = &state;
    state.expected_cpu = XThread::GetCurrentThread()->active_cpu();
    const uint8_t original_cpu = state.expected_cpu;
    *memory->TranslateVirtual<rex::be<uint32_t>*>(state.lock) = 0;
    const auto initialize = [&](uint32_t address, uint32_t routine, uint32_t context) {
        ctx.r3.u32 = address; ctx.r4.u32 = routine; ctx.r5.u32 = context;
        InvokeTitleImport("KeInitializeDpc", ctx, base);
    };
    const auto insert = [&](uint32_t address, uint32_t arg) {
        ctx.r3.u32 = address; ctx.r4.u32 = arg; ctx.r5.u32 = 0x55;
        InvokeTitleImport("KeInsertQueueDpc", ctx, base);
        return ctx.r3.u32;
    };
    initialize(state.first, active_test->dpc_callback, state.context);
    initialize(state.second, active_test->dpc_callback, state.context);
    auto* first = memory->TranslateVirtual<XDPC*>(state.first);
    auto* second = memory->TranslateVirtual<XDPC*>(state.second);
    bool okay = uint16_t(first->type) == 19 && !first->selected_cpu_number &&
        !first->desired_cpu_number && !uint32_t(first->list_entry.flink_ptr) &&
        !uint32_t(first->list_entry.blink_ptr) && uint32_t(first->routine) == active_test->dpc_callback &&
        uint32_t(first->context) == state.context && !uint32_t(first->arg1) && !uint32_t(first->arg2);
    const auto* first_bytes = memory->TranslateVirtual(state.first);
    okay = first_bytes[0] == 0 && first_bytes[1] == 19 && okay;
    pcr->current_irql = IRQL_DISPATCH;
    okay = insert(state.first, 0x10) == 1 && insert(state.second, 0xDEAD) == 1 && okay;
    okay = insert(state.first, 0xBAD) == 0 && uint32_t(first->arg1) == 0x10 &&
        uint32_t(first->arg2) == 0x55 && !state.count &&
        uint32_t(first->list_entry.flink_ptr) == state.second + 4 &&
        uint32_t(second->list_entry.blink_ptr) == state.first + 4 && okay;
    okay = RemoveGuestDpc(state.second) == 1 && RemoveGuestDpc(state.second) == 0 && okay;
    pcr->current_irql = 0;
    const PPCContext before = ctx;
    DrainGuestDpcs();
    okay = state.count == 1 && ctx.r20.u64 == before.r20.u64 && ctx.r31.u64 == before.r31.u64 &&
        ctx.lr == before.lr && ctx.r1.u64 == before.r1.u64 && ctx.r13.u64 == before.r13.u64 && okay;
    pcr->current_irql = IRQL_DISPATCH;
    okay = insert(state.first, 0x11) == 1 && insert(state.second, 0x12) == 1 && okay;
    pcr->current_irql = 0; DrainGuestDpcs();
    pcr->current_irql = 3;
    okay = insert(state.first, 0x20) == 1 && okay;
    DrainGuestDpcs(); okay = state.count == 3 && okay;
    pcr->current_irql = IRQL_DISPATCH;
    DrainGuestDpcs(); okay = state.count == 3 && okay;
    pcr->current_irql = 0; DrainGuestDpcs();
    ctx.r3.u32 = state.lock; InvokeTitleImport("KfAcquireSpinLock", ctx, base);
    const uint32_t previous = ctx.r3.u32;
    okay = insert(state.first, 0x22) == 1 && state.count == 4 && okay;
    ctx.r3.u32 = state.lock; ctx.r4.u32 = previous;
    InvokeTitleImport("KfReleaseSpinLock", ctx, base);
    okay = state.count == 5 && okay;
    okay = insert(state.first, 0x30) == 1 && state.count == 7 && okay;
    auto* thread = XThread::GetCurrentThread();
    uint64_t args[]{state.first};
    const auto result = runtime->function_dispatcher()->ExecuteInterrupt(
        thread->thread_state(), active_test->dpc_interrupt_callback, args, 1);
    constexpr std::array<uint32_t, 8> expected{0x10, 0x11, 0x12, 0x20, 0x22, 0x30, 0x31, 0x40};
    okay = result == 0xD0C047 && state.count == expected.size() && state.okay &&
        std::equal(expected.begin(), expected.end(), state.order.begin()) &&
        uint32_t(pcr->tls_ptr) == old_tls && !pcr->current_irql && okay;
    // The title directly stores target+1 at XDPC+3 after initialization.
    // Check all six logical IDs using that same byte layout.
    for (uint8_t cpu = 0; cpu < 6; ++cpu) {
        first->desired_cpu_number = cpu + 1;
        state.expected_cpu = cpu;
        const uint32_t count = state.count;
        okay = insert(state.first, 0x50 + cpu) == 1 && state.count == count + 1 &&
            XThread::GetCurrentThread()->active_cpu() == original_cpu && state.okay && okay;
    }
    state.expected_cpu = original_cpu;

    // Exercise the unchanged original callback observed in crash-0.46. It
    // stores SystemArgument1 in a result slot, increments its index and sets
    // a caller-owned auto-reset event at context+60.
    const uint32_t context = scratch + 128;
    memory->Fill(context, 112, 0);
    auto* event = memory->TranslateVirtual<X_KEVENT*>(context + 60);
    event->header.type = 1;
    initialize(state.first, 0x8237C988, context);
    first->desired_cpu_number = 6;
    ctx.r3.u32 = state.first; ctx.r4.u32 = 0x12345678; ctx.r5.u32 = 0;
    InvokeTitleImport("KeInsertQueueDpc", ctx, base);
    okay = ctx.r3.u32 == 1 && XThread::GetCurrentThread()->active_cpu() == original_cpu &&
        *memory->TranslateVirtual<rex::be<uint32_t>*>(context + 92) == 0x12345678 &&
        *memory->TranslateVirtual<rex::be<uint32_t>*>(context + 84) == 1 && okay;
    *memory->TranslateVirtual<rex::be<uint64_t>*>(scratch + 240) = 0;
    const auto wait = [&] {
        ctx.r3.u32 = context + 60; ctx.r4.u32 = 0; ctx.r5.u32 = 1;
        ctx.r6.u32 = 0; ctx.r7.u32 = scratch + 240;
        InvokeTitleImport("KeWaitForSingleObject", ctx, base);
        return ctx.r3.u32;
    };
    okay = wait() == X_STATUS_SUCCESS && wait() == X_STATUS_TIMEOUT && okay;
    const uint32_t handle = event->header.wait_list_blink;
    if (!handle || uint32_t(event->header.wait_list_flink) != kXObjSignature) Stop("original DPC event registration");
    ctx.r3.u32 = handle; InvokeTitleImport("NtClose", ctx, base);
    okay = ctx.r3.u32 == X_STATUS_SUCCESS && !RemoveGuestDpc(state.first) && !RemoveGuestDpc(state.second) && okay;
    const auto* bytes = memory->TranslateVirtual(scratch);
    for (unsigned i = 0; i < 256; ++i)
        if (i < 16 || (i >= 44 && i < 64) || (i >= 92 && i < 112) ||
            (i >= 116 && i < 128) || i >= 248) okay = bytes[i] == 0xA5 && okay;
    okay = ctx.r1.u64 == saved.r1.u64 && ctx.r13.u64 == saved.r13.u64 &&
        uint32_t(pcr->tls_ptr) == old_tls && okay;
    pcr->current_irql = old_irql; ctx = saved; dpc_probe = nullptr;
    memory->SystemHeapFree(scratch);
    REXLOG_INFO("Bound DPC initialize/insert / FIFO / duplicate arguments / cancel / requeue / ISR exit / spinlock lowering / six logical CPU targets / IRQL TLS registers / original 8237C988 event: {} (worker {})", okay ? "PASS" : "FAIL", index);
    return okay;
}
