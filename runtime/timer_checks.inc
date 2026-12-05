uint32_t timer_completion_thunk=0;
void TimerCompletionProbe(PPCContext& ctx,uint8_t*) {
    auto* memory=rex::Runtime::instance()->memory();
    auto* record=memory->TranslateVirtual<rex::be<uint32_t>*>(ctx.r3.u32);
    if(uint32_t(record[0])!=0x54494D45||uint32_t(record[1])!=XThread::GetCurrentThreadId()||
       !(uint64_t(ctx.r5.u32)<<32|ctx.r4.u32))Stop("timer APC arguments or creator thread");
    record[2]=uint32_t(record[2])+1;record[3]=ctx.r4.u32;record[4]=ctx.r5.u32;
    ctx.r3.u32=0;
}
bool VerifyTimerImports(PPCContext& ctx,uint8_t* base,unsigned worker) {
    auto* memory=rex::Runtime::instance()->memory();const PPCContext saved=ctx;
    const uint32_t scratch=memory->SystemHeapAlloc(512);if(!scratch||!timer_completion_thunk)Stop("timer scratch/thunk");
    memory->Fill(scratch,512,0xA5);unsigned checks=0;
    auto word=[&](uint32_t off){return memory->TranslateVirtual<rex::be<uint32_t>*>(scratch+off);};
    auto quad=[&](uint32_t off){return memory->TranslateVirtual<rex::be<uint64_t>*>(scratch+off);};
    auto call=[&](const char* name){InvokeTitleImport(name,ctx,base);if(ctx.r1.u64!=saved.r1.u64||ctx.r13.u64!=saved.r13.u64||std::memcmp(&ctx.r14,&saved.r14,18*sizeof(ctx.r14)))Stop("timer callee-saved PPC state");return ctx.r3.u32;};
    auto check=[&](bool good,const char* message){++checks;if(!good)Stop(message);};
    auto create=[&](uint32_t type,uint32_t expected,uint32_t attrs=0){ctx.r3.u32=scratch+16;ctx.r4.u32=attrs;ctx.r5.u32=type;check(call("NtCreateTimer")==expected,"timer create status");return uint32_t(*word(16));};
    auto close=[&](uint32_t handle){ctx.r3.u32=handle;check(call("NtClose")==0,"timer close");};
    auto wait=[&](uint32_t handle,int64_t timeout=0,bool alertable=false){*quad(32)=uint64_t(timeout);ctx.r3.u32=handle;ctx.r4.u32=0;ctx.r5.u32=alertable;ctx.r6.u32=scratch+32;return call("NtWaitForSingleObjectEx");};
    auto arm=[&](uint32_t handle,int64_t due,uint32_t period=0,uint32_t routine=0,bool resume=false){*quad(24)=uint64_t(due);ctx.r3.u32=handle;ctx.r4.u32=scratch+24;ctx.r5.u32=routine;ctx.r6.u32=1;ctx.r7.u32=scratch+128;ctx.r8.u32=resume;ctx.r9.u32=period;ctx.r10.u32=0;return call("NtSetTimerEx");};
    auto cancel=[&](uint32_t handle,bool output=true){ctx.r3.u32=handle;ctx.r4.u32=output?scratch+40:0;return call("NtCancelTimer");};
    create(2,X_STATUS_INVALID_PARAMETER);check(*word(16)==0xA5A5A5A5,"invalid timer preserves handle");
    const uint32_t manual=create(0,0),automatic=create(1,0);
    check(wait(manual)==X_STATUS_TIMEOUT&&wait(automatic)==X_STATUS_TIMEOUT,"timers initially unsignaled");
    check(arm(manual,-200000)==0,"manual relative timer arm");
    check(wait(manual,-50000000)==0&&wait(manual)==0,"manual timer signal persists");
    check(cancel(manual)==0&&*word(40)==1&&wait(manual)==0,"cancel reads and preserves manual signal");
    check(arm(manual,-100000000)==0&&wait(manual)==X_STATUS_TIMEOUT,"rearm clears prior signal");
    check(cancel(manual)==0&&*word(40)==0&&wait(manual,-300000)==X_STATUS_TIMEOUT,"cancel stops future fire and reads unsignaled state");
    const uint64_t absolute=rex::chrono::Clock::QueryGuestSystemTime()+200000;
    check(arm(automatic,int64_t(absolute))==0&&wait(automatic,-50000000)==0&&wait(automatic)==X_STATUS_TIMEOUT,"absolute timer and automatic reset");
    check(arm(automatic,1)==0&&wait(automatic,-50000000)==0,"past absolute deadline fires");
    check(arm(automatic,-200000,0,0,true)==X_STATUS_TIMER_RESUME_IGNORED&&wait(automatic,-50000000)==0,"resume ignored still arms timer");
    check(arm(automatic,-100000,20)==0,"periodic timer arm");
    for(unsigned i=0;i<3;++i)check(wait(automatic,-50000000)==0,"periodic timer recurrence");
    check(cancel(automatic)==0&&*word(40)<=1,"periodic cancellation snapshot");
    if(*word(40))check(wait(automatic)==0,"drain preserved periodic signal");
    check(wait(automatic,-600000)==X_STATUS_TIMEOUT,"periodic timer stopped");
    check(arm(automatic,-200000)==0&&arm(automatic,-100000000)==0,"replace pending deadline");
    check(wait(automatic,-600000)==X_STATUS_TIMEOUT&&cancel(automatic,false)==0,"old timer generation cannot fire after rearm");
    // A real guest APC must run on the creator, with arg/FILETIME low/high.
    *word(128)=0x54494D45;*word(132)=XThread::GetCurrentThreadId();*word(136)=0;
    check(arm(automatic,-200000,0,timer_completion_thunk)==0,"timer APC arm");
    check(wait(automatic,-50000000)==0,"timer APC deadline signal");
    check(wait(automatic,-50000000,true)==X_STATUS_USER_APC&&*word(136)==1,"timer APC delivered exactly once to creator");
    check(cancel(automatic,false)==0,"timer APC cancellation");
    check(arm(automatic,INT64_MIN)==X_STATUS_INVALID_PARAMETER,"timer invalid signed deadline");
    check(arm(automatic,-100000,UINT32_MAX)==X_STATUS_INVALID_PARAMETER,"timer negative period rejected");
    check(arm(0xDEADBEEF,-100000)==X_STATUS_INVALID_HANDLE,"timer invalid set handle");
    *word(40)=0xA5A5A5A5;check(cancel(0xDEADBEEF)==X_STATUS_INVALID_HANDLE&&*word(40)==0xA5A5A5A5,"timer invalid cancel preserves output");
    ctx.r3.u32=scratch+48;ctx.r4.u32=0;ctx.r5.u32=1;ctx.r6.u32=0;
    check(call("NtCreateEvent")==0,"timer wrong-type fixture event");const uint32_t event=*word(48);
    check(arm(event,-100000)==X_STATUS_INVALID_HANDLE&&cancel(event)==X_STATUS_INVALID_HANDLE,"timer wrong object type rejected");close(event);
    // Closing a pending timer must stop its callback before scratch is freed.
    check(arm(automatic,-100000000,0,timer_completion_thunk)==0,"timer pending close arm");close(automatic);
    check(wait(automatic)==X_STATUS_INVALID_HANDLE,"closed timer handle invalid");close(manual);
    for(uint32_t off:{0u,12u,20u,44u,124u,148u,508u})check(*word(off)==0xA5A5A5A5,"timer memory canary");
    ctx=saved;memory->SystemHeapFree(scratch);
    REXLOG_INFO("Bound NT timer group / relative and absolute deadlines / manual-auto reset / recurrence / cancel state / resume ignored / creator APC / pending close / invalid handles and PPC canaries: PASS (worker {}, {} checks)",worker,checks);
    return true;
}
