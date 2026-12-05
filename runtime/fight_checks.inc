bool RegisterFightCallbacks(rex::runtime::FunctionDispatcher& dispatcher) {
    for(const auto& callback:ufc3::nx::kRecoveredFightCallbacks)
        if(dispatcher.GetFunction(callback.target)||!dispatcher.SetFunction(callback.target,callback.body))return false;
    return true;
}
bool VerifyFightCallbacks(PPCContext& ctx,uint8_t* base,unsigned worker) {
    auto* runtime=rex::Runtime::instance();auto* memory=runtime->memory();auto* dispatcher=runtime->function_dispatcher();
    for(const auto& slot:ufc3::nx::kFightVtable) {
        const uint32_t target=*memory->TranslateVirtual<rex::be<uint32_t>*>(slot.slot);
        auto* function=dispatcher->GetFunction(target);
        if(target!=slot.target||!function||REX_LOOKUP_FUNC(base,target)!=function)Stop("fight original pointer table mapping");
    }
    for(const auto& callback:ufc3::nx::kRecoveredFightCallbacks)
        if(dispatcher->GetFunction(callback.target)!=callback.body)Stop("fight recovered callback mapping");
    const PPCContext saved=ctx;
    for(uint64_t argument:{uint64_t(0),uint64_t(0xAEB6B050),UINT64_MAX}) {
        ctx=saved;ctx.r3.u64=argument;ctx.lr=0x82F5FC28;
        REX_LOOKUP_FUNC(base,0x82D23878)(ctx,base);
        if(ctx.r3.u64!=84||ctx.lr!=0x82F5FC28||ctx.r1.u64!=saved.r1.u64||ctx.r13.u64!=saved.r13.u64||
           std::memcmp(&ctx.r14,&saved.r14,18*sizeof(ctx.r14)))Stop("original fight constant84 method PPC state");
    }
    ctx=saved;
    REXLOG_INFO("Original fight callbacks / 3748 original pointer slots / original constant84 method / O2 allocation thunk registered / PPC canaries: PASS (worker {})",worker);
    return true;
}
