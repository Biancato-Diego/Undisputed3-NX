// Auxiliary XThreads really execute a busy loop without cooperative polling.
// The peer must be stopped by Horizon, not by a synthetic success return.
void SuspendProbeThread(PPCContext& ctx,uint8_t* base) {
    const uint32_t slot=ctx.r3.u32;
    if (slot>=active_test->suspend_probes.size()) Stop("suspend probe slot");
    auto& probe=active_test->suspend_probes[slot];
    const uint32_t handle=probe.handle.load(std::memory_order_acquire);
    if (!handle) Stop("suspend probe handle publication");
    probe.entered->Set();
    if (slot&1) {
        ctx.r3.u32=handle;ctx.r4.u32=probe.self_output;
        InvokeTitleImport("NtSuspendThread",ctx,base);
        probe.self_status=ctx.r3.u32;
        probe.self_previous=uint32_t(*reinterpret_cast<rex::be<uint32_t>*>(base+probe.self_output));
        probe.self_returned.store(true,std::memory_order_release);
    }
    while (!probe.stop.load(std::memory_order_acquire)) probe.ticks.fetch_add(1,std::memory_order_relaxed);
    ctx.r3.u32=0x5500+slot;
}
bool VerifySuspendImports(PPCContext& ctx,uint8_t* base,unsigned worker) {
    auto* memory=rex::Runtime::instance()->memory();
    auto* kernel=rex::Runtime::instance()->kernel_state();
    const PPCContext saved=ctx;
    const uint32_t scratch=memory->SystemHeapAlloc(128);
    if (!scratch) Stop("suspend test scratch");
    memory->Fill(scratch,128,0xA5);
    auto write=[&](uint32_t a,uint32_t v){*memory->TranslateVirtual<rex::be<uint32_t>*>(a)=v;};
    auto read=[&](uint32_t a){return uint32_t(*memory->TranslateVirtual<rex::be<uint32_t>*>(a));};
    auto change=[&](const char* name,uint32_t handle,uint32_t* previous) {
        write(scratch+16,0xA5A5A5A5);ctx.r3.u32=handle;ctx.r4.u32=previous?scratch+16:0;
        InvokeTitleImport(name,ctx,base);
        if (previous) *previous=read(scratch+16);
        return ctx.r3.u32;
    };
    auto need=[&](bool condition,const char* message){if (!condition) Stop(message);};
    auto until=[&](auto predicate,const char* message) {
        const auto deadline=std::chrono::steady_clock::now()+5s;
        while (!predicate()) {
            if (std::chrono::steady_clock::now()>=deadline) Stop(message);
            rex::thread::Sleep(100us);
        }
    };
    bool okay=true;
    for (unsigned mode=0;mode<2;++mode) {
        const uint32_t slot=worker*2+mode;
        auto& probe=active_test->suspend_probes[slot];
        probe.self_output=scratch+64;
        ctx.r3.u32=scratch+8;ctx.r4.u32=0;ctx.r5.u32=scratch+12;ctx.r6.u32=0;
        ctx.r7.u32=active_test->suspend_callback;ctx.r8.u32=slot;ctx.r9.u32=1;
        InvokeTitleImport("ExCreateThread",ctx,base);
        need(ctx.r3.u32==X_STATUS_SUCCESS,"suspend auxiliary XThread creation");
        const uint32_t handle=read(scratch+8);
        auto target=kernel->object_table()->LookupObject<XThread>(handle);
        need(bool(target),"suspend auxiliary XThread lookup");
        probe.handle.store(handle,std::memory_order_release);
        uint32_t previous=0;
        if (!mode) {
            // Exercise all valid nesting counts while creation remains paused.
            for (uint32_t count=1;count<127;++count) {
                need(change("NtSuspendThread",handle,&previous)==X_STATUS_SUCCESS && previous==count &&
                     target->suspend_count()==count+1,"nested initially suspended count");
            }
            okay=change("NtSuspendThread",handle,&previous)==0xC000004A && previous==0 && target->suspend_count()==127 && okay;
            for (uint32_t count=127;count>1;--count) {
                need(change("NtResumeThread",handle,&previous)==X_STATUS_SUCCESS && previous==count &&
                     target->suspend_count()==count-1,"nested resume before initial start");
            }
            okay=rex::thread::Wait(probe.entered.get(),false,0ms)==rex::thread::WaitResult::kTimeout && okay;
        }
        need(change("NtResumeThread",handle,&previous)==X_STATUS_SUCCESS && previous==1,"start suspend auxiliary XThread");
        need(rex::thread::Wait(probe.entered.get(),false,5s)==rex::thread::WaitResult::kSuccess,"suspend probe dispatch");
        if (!mode) {
            until([&]{return probe.ticks.load()>0;},"busy XThread made no progress");
            need(change("NtSuspendThread",handle,&previous)==X_STATUS_SUCCESS && previous==0 && target->suspend_count()==1,
                 "native NtSuspendThread busy-loop pause");
            const uint64_t frozen=probe.ticks.load();
            rex::thread::Sleep(5ms);
            okay=probe.ticks.load()==frozen && okay;
            need(change("NtSuspendThread",handle,&previous)==X_STATUS_SUCCESS && previous==1 && target->suspend_count()==2,"nested busy-loop pause");
            need(change("NtResumeThread",handle,&previous)==X_STATUS_SUCCESS && previous==2 && target->suspend_count()==1,"partial busy-loop resume");
            rex::thread::Sleep(5ms);
            okay=probe.ticks.load()==frozen && okay;
            need(change("NtResumeThread",handle,&previous)==X_STATUS_SUCCESS && previous==1 && target->suspend_count()==0,"final busy-loop resume");
            until([&]{return probe.ticks.load()>frozen;},"busy XThread failed to resume");
            okay=change("NtResumeThread",handle,nullptr)==X_STATUS_SUCCESS && target->suspend_count()==0 && okay;
        } else {
            until([&]{return target->suspend_count()==1;},"self-suspend count publication");
            okay=!probe.self_returned.load() && okay;
            need(change("NtSuspendThread",handle,&previous)==X_STATUS_SUCCESS && previous==1 && target->suspend_count()==2,"nested peer pause of self-suspended XThread");
            need(change("NtResumeThread",handle,&previous)==X_STATUS_SUCCESS && previous==2 && target->suspend_count()==1,"partial self-suspend resume");
            rex::thread::Sleep(5ms);okay=!probe.self_returned.load() && okay;
            need(change("NtResumeThread",handle,&previous)==X_STATUS_SUCCESS && previous==1 && target->suspend_count()==0,"final self-suspend resume");
            until([&]{return probe.self_returned.load(std::memory_order_acquire);},"self-suspended XThread failed to wake");
            okay=probe.self_status==X_STATUS_SUCCESS && probe.self_previous==0 && target->suspend_count()==0 && okay;
        }
        probe.stop.store(true,std::memory_order_release);
        *memory->TranslateVirtual<rex::be<uint64_t>*>(scratch+24)=uint64_t(-50000000ll);
        ctx.r3.u32=handle;ctx.r4.u32=0;ctx.r5.u32=0;ctx.r6.u32=scratch+24;
        InvokeTitleImport("NtWaitForSingleObjectEx",ctx,base);
        need(ctx.r3.u32==X_STATUS_SUCCESS,"suspend auxiliary XThread join");
        okay=uint32_t(target->guest_object<X_KTHREAD>()->exit_status)==0x5500+slot && okay;
        okay=change("NtSuspendThread",handle,&previous)==X_STATUS_THREAD_IS_TERMINATING && okay;
        okay=change("NtResumeThread",handle,&previous)==X_STATUS_THREAD_IS_TERMINATING && okay;
        ctx.r3.u32=handle;InvokeTitleImport("NtClose",ctx,base);okay=ctx.r3.u32==X_STATUS_SUCCESS && okay;
        okay=change("NtSuspendThread",handle,&previous)==X_STATUS_INVALID_HANDLE && previous==0 && okay;
        okay=change("NtResumeThread",handle,&previous)==X_STATUS_INVALID_HANDLE && previous==0 && okay;
    }
    // Event handles are valid objects, but must never be cast to XThread.
    ctx.r3.u32=scratch+8;ctx.r4.u32=0;ctx.r5.u32=0;ctx.r6.u32=0;InvokeTitleImport("NtCreateEvent",ctx,base);
    need(ctx.r3.u32==X_STATUS_SUCCESS,"suspend invalid-type event creation");
    const uint32_t event=read(scratch+8);uint32_t previous=0;
    okay=change("NtSuspendThread",event,&previous)==X_STATUS_INVALID_HANDLE && previous==0 && okay;
    okay=change("NtResumeThread",event,&previous)==X_STATUS_INVALID_HANDLE && previous==0 && okay;
    ctx.r3.u32=event;InvokeTitleImport("NtClose",ctx,base);okay=ctx.r3.u32==X_STATUS_SUCCESS && okay;
    for (uint32_t offset:{0u,4u,36u,40u,44u,48u,52u,56u,60u,68u,72u,76u,80u,84u,88u,92u,96u,100u,104u,108u,112u,116u,120u,124u})
        okay=(read(scratch+offset)==0xA5A5A5A5) && okay;
    okay=(ctx.r1.u64==saved.r1.u64 && ctx.r13.u64==saved.r13.u64 &&
          !std::memcmp(&ctx.r14,&saved.r14,18*sizeof(ctx.r14))) && okay;
    ctx=saved;memory->SystemHeapFree(scratch);
    REXLOG_INFO("Bound suspend/resume group / real busy-loop stop / nested counts and limit rollback / self-suspend peer wake / terminated and wrong-type handles / PPC and canaries: {} (worker {})",okay?"PASS":"FAIL",worker);
    return okay;
}
