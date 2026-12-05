bool RegisterFontCallbacks(rex::runtime::FunctionDispatcher& dispatcher) {
    for (const auto& callback:ufc3::nx::kRecoveredFontCallbacks)
        if (dispatcher.GetFunction(callback.target) || !dispatcher.SetFunction(callback.target,callback.body)) return false;
    return true;
}
bool VerifyFontMethods(PPCContext& ctx,uint8_t* base,unsigned worker) {
    auto* runtime=rex::Runtime::instance();
    auto* memory=runtime->memory();
    auto* dispatcher=runtime->function_dispatcher();
    bool okay=true;
    for (const auto& slot:ufc3::nx::kFontVtable) {
        const uint32_t target=*memory->TranslateVirtual<rex::be<uint32_t>*>(slot.slot);
        auto* function=dispatcher->GetFunction(target);
        okay=(target==slot.target && function && REX_LOOKUP_FUNC(base,target)==function) && okay;
    }
    for (const auto& callback:ufc3::nx::kRecoveredFontCallbacks)
        okay=(dispatcher->GetFunction(callback.target)==callback.body) && okay;
    const uint32_t scratch=memory->SystemHeapAlloc(128);
    if (!scratch) Stop("font method test allocation");
    const PPCContext saved=ctx;
    for (uint32_t kind:{0u,1u,2u,3u,0xFFFFFFFFu,0x80000002u}) {
        memory->Fill(scratch,128,0xA5);
        *memory->TranslateVirtual<rex::be<uint32_t>*>(scratch+28)=kind;
        std::array<uint8_t,128> before{};
        std::memcpy(before.data(),memory->TranslateVirtual(scratch),before.size());
        ctx.r3.u32=scratch+16;
        __imp__sub_827446B8(ctx,base);
        okay=(ctx.r3.u32==uint32_t(kind==2) && ctx.r1.u64==saved.r1.u64 && ctx.r13.u64==saved.r13.u64) && okay;
        okay=(!std::memcmp(&ctx.r14,&saved.r14,18*sizeof(ctx.r14))) && okay;
        okay=(!std::memcmp(before.data(),memory->TranslateVirtual(scratch),before.size())) && okay;
    }
    ctx=saved;
    memory->SystemHeapFree(scratch);
    REXLOG_INFO("Original standard-font vtable / 11 registered methods / recovered 827446B8 type query / memory and PPC state: {} (worker {}, 6 cases)",okay?"PASS":"FAIL",worker);
    return okay;
}
