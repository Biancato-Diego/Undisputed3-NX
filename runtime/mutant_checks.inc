bool VerifyMutantImports(PPCContext& ctx,uint8_t* base,unsigned worker) {
    auto* memory=rex::Runtime::instance()->memory();
    auto& shared=*active_test;
    const PPCContext saved=ctx;
    const uint32_t scratch=memory->SystemHeapAlloc(256);
    if (!scratch) Stop("mutant test scratch");
    memory->Fill(scratch,256,0xA5);
    auto read=[&](uint32_t a){return uint32_t(*memory->TranslateVirtual<rex::be<uint32_t>*>(a));};
    auto create=[&](uint32_t attrs,bool owned,uint32_t expected) {
        ctx.r3.u32=scratch+16;ctx.r4.u32=attrs;ctx.r5.u32=owned;
        InvokeTitleImport("NtCreateMutant",ctx,base);
        if(ctx.r3.u32!=expected || !read(scratch+16)) Stop("mutant creation status/handle");
        return read(scratch+16);
    };
    auto release=[&](uint32_t h,uint32_t flags=0) {
        ctx.r3.u32=h;ctx.r4.u32=flags;InvokeTitleImport("NtReleaseMutant",ctx,base);return ctx.r3.u32;
    };
    auto wait=[&](uint32_t h,bool timed=false) {
        *memory->TranslateVirtual<rex::be<uint64_t>*>(scratch+24)=timed?uint64_t(-int64_t(50000000)):0;
        ctx.r3.u32=h;ctx.r4.u32=0;ctx.r5.u32=0;ctx.r6.u32=scratch+24;
        InvokeTitleImport("NtWaitForSingleObjectEx",ctx,base);return ctx.r3.u32;
    };
    auto close=[&](uint32_t h) {
        ctx.r3.u32=h;InvokeTitleImport("NtClose",ctx,base);return ctx.r3.u32==X_STATUS_SUCCESS;
    };
    bool okay=true;
    const uint32_t local=create(0,false,X_STATUS_SUCCESS);
    okay=wait(local)==X_STATUS_SUCCESS && okay;
    okay=wait(local)==X_STATUS_SUCCESS && okay;
    okay=release(local)==X_STATUS_SUCCESS && okay;
    okay=release(local)==X_STATUS_SUCCESS && okay;
    okay=release(local)==X_STATUS_MUTANT_NOT_OWNED && okay;
    okay=release(local,1)==X_STATUS_INVALID_PARAMETER && okay;
    okay=close(local) && okay;
    okay=wait(local)==X_STATUS_INVALID_HANDLE && okay;
    okay=release(local)==X_STATUS_INVALID_HANDLE && okay;
    // Named duplicate preserves the initial owner's two recursion levels.
    const auto name=fmt::format("\\BaseNamedObjects\\ufc3-mutant-probe-{}",worker);
    std::memcpy(memory->TranslateVirtual(scratch+128),name.c_str(),name.size()+1);
    auto* ansi=memory->TranslateVirtual<X_ANSI_STRING*>(scratch+64);
    ansi->length=uint16_t(name.size());ansi->maximum_length=uint16_t(name.size()+1);ansi->pointer=scratch+128;
    auto* attrs=memory->TranslateVirtual<X_OBJECT_ATTRIBUTES*>(scratch+80);
    std::memset(attrs,0,sizeof(*attrs));attrs->name_ptr=scratch+64;attrs->attributes=64;
    const uint32_t named=create(scratch+80,true,X_STATUS_SUCCESS);
    const uint32_t duplicate=create(scratch+80,false,X_STATUS_OBJECT_NAME_EXISTS);
    okay=duplicate==named && wait(named)==X_STATUS_SUCCESS && okay;
    okay=release(duplicate)==X_STATUS_SUCCESS && okay;
    okay=release(named)==X_STATUS_SUCCESS && okay;
    okay=close(duplicate) && close(named) && okay;
    if(worker==0) {
        const uint32_t handle=create(0,true,X_STATUS_SUCCESS);
        shared.mutant_handle.store(handle,std::memory_order_release);
        shared.mutant_held->Set();Await(shared.mutant_attempted.get());
        okay=wait(handle)==X_STATUS_SUCCESS && okay;
        okay=release(handle)==X_STATUS_SUCCESS && okay;
        shared.mutant_partial->Set();Await(shared.mutant_still_held.get());
        okay=release(handle)==X_STATUS_SUCCESS && okay;
        shared.mutant_released->Set();Await(shared.mutant_done.get());
        okay=release(handle)==X_STATUS_MUTANT_NOT_OWNED && okay;
        okay=close(handle) && okay;
    } else {
        Await(shared.mutant_held.get());
        const uint32_t handle=shared.mutant_handle.load(std::memory_order_acquire);
        okay=release(handle)==X_STATUS_MUTANT_NOT_OWNED && wait(handle)==X_STATUS_TIMEOUT && okay;
        shared.mutant_attempted->Set();Await(shared.mutant_partial.get());
        okay=wait(handle)==X_STATUS_TIMEOUT && okay;
        shared.mutant_still_held->Set();Await(shared.mutant_released.get());
        okay=wait(handle,true)==X_STATUS_SUCCESS && release(handle)==X_STATUS_SUCCESS && okay;
        shared.mutant_done->Set();
    }
    // Native ownership is released as abandoned by the actual thread-exit hook.
    auto abandoned=rex::thread::Mutant::Create(false);
    std::atomic<bool> acquired{false};
    rex::thread::Thread::CreationParameters params;params.stack_size=65536;
    auto owner=rex::thread::Thread::Create(params,[&]{
        acquired.store(rex::thread::Wait(abandoned.get(),false,1s)==rex::thread::WaitResult::kSuccess);
    });
    if(!owner || rex::thread::Wait(owner.get(),false,3s)!=rex::thread::WaitResult::kSuccess) Stop("mutant abandonment worker");
    okay=acquired.load() && rex::thread::Wait(abandoned.get(),false,1s)==rex::thread::WaitResult::kAbandoned && okay;
    okay=abandoned->Release() && okay;
    for(uint32_t i=0;i<16;++i) okay=memory->TranslateVirtual<uint8_t*>(scratch)[i]==0xA5 && okay;
    for(uint32_t i=240;i<256;++i) okay=memory->TranslateVirtual<uint8_t*>(scratch)[i]==0xA5 && okay;
    okay=ctx.r1.u64==saved.r1.u64 && ctx.r13.u64==saved.r13.u64 && okay;
    ctx=saved;memory->SystemHeapFree(scratch);
    REXLOG_INFO("Bound mutant create/release group / initial owner / recursion / named duplicate / nonowner rejection / real cross-thread handoff / timeout / close / native abandonment: {} (worker {})",okay?"PASS":"FAIL",worker);
    return okay;
}
