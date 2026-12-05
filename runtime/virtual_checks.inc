// Original ten PPC instructions at 8258A2A0, byte-verified against the title image.
// Observed in CPU-vs-CPU combat; preserve argument shuffle and tail-call slot32.
DEFINE_REX_FUNC(sub_8258A2A0) {
    REX_FUNC_PROLOGUE();
    ctx.r3.u64 = REX_LOAD_U32(ctx.r4.u32);
    ctx.r11.u64 = ctx.r5.u64;
    ctx.r5.u64 = ctx.r6.u64;
    ctx.r6.u64 = ctx.r7.u64;
    ctx.r7.u64 = ctx.r9.u64;
    ctx.r4.u64 = ctx.r11.u64;
    ctx.r10.u64 = REX_LOAD_U32(ctx.r3.u32);
    ctx.r9.u64 = REX_LOAD_U32(ctx.r10.u32 + 32);
    ctx.ctr.u64 = ctx.r9.u64;
    REX_CALL_INDIRECT_FUNC(ctx.ctr.u32);
    return;
}
// Original six PPC instructions at 8258A2F0, verified against local-image bytes.
// Adapter: load object through r4, forward r5 as r4, tail-call vtable slot 36.
DEFINE_REX_FUNC(sub_8258A2F0) {
    REX_FUNC_PROLOGUE();
    ctx.r3.u64 = REX_LOAD_U32(ctx.r4.u32);
    ctx.r4.u64 = ctx.r5.u64;
    ctx.r11.u64 = REX_LOAD_U32(ctx.r3.u32);
    ctx.r10.u64 = REX_LOAD_U32(ctx.r11.u32 + 36);
    ctx.ctr.u64 = ctx.r10.u64;
    REX_CALL_INDIRECT_FUNC(ctx.ctr.u32);
    return;
}
// Original six-instruction adapter at 8258A308; byte-verified against the title image.
DEFINE_REX_FUNC(sub_8258A308) {
    REX_FUNC_PROLOGUE();
    ctx.r3.u64 = REX_LOAD_U32(ctx.r4.u32);
    ctx.r6.u64 = ctx.r7.u64;
    ctx.r11.u64 = REX_LOAD_U32(ctx.r3.u32);
    ctx.r10.u64 = REX_LOAD_U32(ctx.r11.u32 + 40);
    ctx.ctr.u64 = ctx.r10.u64;
    REX_CALL_INDIRECT_FUNC(ctx.ctr.u32);
    return;
}
// Original six-instruction adapter at 8258A320; byte-verified against the title image.
DEFINE_REX_FUNC(sub_8258A320) {
    REX_FUNC_PROLOGUE();
    ctx.r3.u64 = REX_LOAD_U32(ctx.r4.u32);
    ctx.r4.u64 = ctx.r5.u64;
    ctx.r11.u64 = REX_LOAD_U32(ctx.r3.u32);
    ctx.r10.u64 = REX_LOAD_U32(ctx.r11.u32 + 44);
    ctx.ctr.u64 = ctx.r10.u64;
    REX_CALL_INDIRECT_FUNC(ctx.ctr.u32);
    return;
}
// Original six-instruction adapter at 8258A338; byte-verified against the title image.
DEFINE_REX_FUNC(sub_8258A338) {
    REX_FUNC_PROLOGUE();
    ctx.r3.u64 = REX_LOAD_U32(ctx.r4.u32);
    ctx.r4.u64 = ctx.r5.u64;
    ctx.r11.u64 = REX_LOAD_U32(ctx.r3.u32);
    ctx.r10.u64 = REX_LOAD_U32(ctx.r11.u32 + 48);
    ctx.ctr.u64 = ctx.r10.u64;
    REX_CALL_INDIRECT_FUNC(ctx.ctr.u32);
    return;
}
// Original six-instruction adapter at 8258A350; byte-verified against the title image.
DEFINE_REX_FUNC(sub_8258A350) {
    REX_FUNC_PROLOGUE();
    ctx.r3.u64 = REX_LOAD_U32(ctx.r4.u32);
    ctx.r4.u64 = ctx.r5.u64;
    ctx.r11.u64 = REX_LOAD_U32(ctx.r3.u32);
    ctx.r10.u64 = REX_LOAD_U32(ctx.r11.u32 + 52);
    ctx.ctr.u64 = ctx.r10.u64;
    REX_CALL_INDIRECT_FUNC(ctx.ctr.u32);
    return;
}
bool RegisterVirtualCallbacks(rex::runtime::FunctionDispatcher& dispatcher) {
    if(dispatcher.GetFunction(0x8258A2A0)||!dispatcher.SetFunction(0x8258A2A0,&__imp__sub_8258A2A0))return false;
    if(dispatcher.GetFunction(0x8258A308)||!dispatcher.SetFunction(0x8258A308,&__imp__sub_8258A308))return false;
    if(dispatcher.GetFunction(0x8258A320)||!dispatcher.SetFunction(0x8258A320,&__imp__sub_8258A320))return false;
    if(dispatcher.GetFunction(0x8258A338)||!dispatcher.SetFunction(0x8258A338,&__imp__sub_8258A338))return false;
    if(dispatcher.GetFunction(0x8258A350)||!dispatcher.SetFunction(0x8258A350,&__imp__sub_8258A350))return false;
    if(dispatcher.GetFunction(0x8258A2F0)||!dispatcher.SetFunction(0x8258A2F0,&__imp__sub_8258A2F0))return false;
    for(const auto& callback:ufc3::nx::kRecoveredVirtualCallbacks)
        if(dispatcher.GetFunction(callback.target)||!dispatcher.SetFunction(callback.target,callback.body))return false;
    return true;
}
bool VerifyVirtualCallbacks(PPCContext& ctx,uint8_t* base,unsigned worker) {
    auto* runtime=rex::Runtime::instance();auto* memory=runtime->memory();auto* dispatcher=runtime->function_dispatcher();
    if(dispatcher->GetFunction(0x8258A2A0)!=&__imp__sub_8258A2A0 || REX_LOOKUP_FUNC(base,0x8258A2A0)!=&__imp__sub_8258A2A0)Stop("CPU fight adapter mapping");
    if(dispatcher->GetFunction(0x8258A308)!=&__imp__sub_8258A308 || REX_LOOKUP_FUNC(base,0x8258A308)!=&__imp__sub_8258A308)Stop("original fight adapter mapping");
    if(dispatcher->GetFunction(0x8258A320)!=&__imp__sub_8258A320 || REX_LOOKUP_FUNC(base,0x8258A320)!=&__imp__sub_8258A320)Stop("original fight adapter mapping");
    if(dispatcher->GetFunction(0x8258A338)!=&__imp__sub_8258A338 || REX_LOOKUP_FUNC(base,0x8258A338)!=&__imp__sub_8258A338)Stop("original fight adapter mapping");
    if(dispatcher->GetFunction(0x8258A350)!=&__imp__sub_8258A350 || REX_LOOKUP_FUNC(base,0x8258A350)!=&__imp__sub_8258A350)Stop("original fight adapter mapping");
    for(const auto& slot:ufc3::nx::kVirtualPointerSlots) {
        const uint32_t target=*memory->TranslateVirtual<rex::be<uint32_t>*>(slot.slot);
        auto* function=dispatcher->GetFunction(target);
        if(target!=slot.target||!function||REX_LOOKUP_FUNC(base,target)!=function)Stop("audited original pointer table mapping");
    }
    for(const auto& callback:ufc3::nx::kRecoveredVirtualCallbacks)
        if(dispatcher->GetFunction(callback.target)!=callback.body)Stop("audited recovered callback mapping");
    const PPCContext saved=ctx;const uint32_t scratch=memory->SystemHeapAlloc(1024);
    if(!scratch)Stop("audited getter scratch");memory->Fill(scratch,1024,0xA5);
    auto write=[&](uint32_t address,uint32_t value){*memory->TranslateVirtual<rex::be<uint32_t>*>(address)=value;};
    const uint32_t object=scratch+32,inner=scratch+256;
    write(object+4,inner);unsigned cases=0;
    std::array<uint8_t,1024> expected{};
    auto preserved=[&]{return ctx.lr==0x82F5FC28&&ctx.r1.u64==saved.r1.u64&&ctx.r13.u64==saved.r13.u64&&!std::memcmp(&ctx.r14,&saved.r14,18*sizeof(ctx.r14));};
    for(uint32_t value:{0u,1u,0x80000000u,0xFFFFFFFFu}) {
        write(inner+128,value);std::memcpy(expected.data(),memory->TranslateVirtual(scratch),expected.size());
        ctx=saved;ctx.r3.u64=object;ctx.lr=0x82F5FC28;
        REX_LOOKUP_FUNC(base,0x82E82B40)(ctx,base);
        if(ctx.r3.u64!=value||!preserved()||std::memcmp(expected.data(),memory->TranslateVirtual(scratch),expected.size()))
            Stop("original nested getter BE value or PPC/memory canary");
        ++cases;
    }
    // These independently recovered tiny methods are also in the audited tables.
    for(const auto [target,offset]:std::array<std::pair<uint32_t,uint32_t>,2>{{{0x823DD7E8,364},{0x823DD808,284}}}) {
        ctx=saved;ctx.r3.u64=object;ctx.lr=0x82F5FC28;
        REX_LOOKUP_FUNC(base,target)(ctx,base);
        if(ctx.r3.u64!=object+offset||!preserved())Stop("original subobject getter offset or PPC canary");++cases;
    }
    ctx=saved;ctx.r3.u64=UINT64_MAX;ctx.lr=0x82F5FC28;
    REX_LOOKUP_FUNC(base,0x82A06710)(ctx,base);
    if(ctx.r3.u64!=13||!preserved())Stop("original constant13 method or PPC canary");++cases;
    ctx=saved;memory->SystemHeapFree(scratch);
    REXLOG_INFO("Original audited virtual callbacks / complete selected pointer runs / nested BE getter / subobject offsets / constant13 / PPC and memory canaries: PASS (worker {}, {} semantic cases)",worker,cases);
    return true;
}
