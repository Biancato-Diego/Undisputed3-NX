// Isolated probes execute the original forwarding methods with controlled
// guest objects. The probe thunk is never installed on a live title object.
struct MediaObservation { uint32_t calls=0, object=0, arg4=0, arg5=0; };
thread_local MediaObservation* media_observation=nullptr;
void MediaProbe(PPCContext& ctx,uint8_t*) {
    if (media_observation) {
        ++media_observation->calls;
        media_observation->object=ctx.r3.u32;
        media_observation->arg4=ctx.r4.u32;
        media_observation->arg5=ctx.r5.u32;
    }
    ctx.r3.u32=0x54000001;
}
bool RegisterMediaCallbacks(rex::runtime::FunctionDispatcher& dispatcher) {
    for (const auto& callback:ufc3::nx::kRecoveredMediaCallbacks)
        if (dispatcher.GetFunction(callback.target) || !dispatcher.SetFunction(callback.target,callback.body)) return false;
    return true;
}
bool VerifyMediaMethods(PPCContext& ctx,uint8_t* base,unsigned worker) {
    auto* runtime=rex::Runtime::instance();
    auto* memory=runtime->memory();
    auto* dispatcher=runtime->function_dispatcher();
    bool okay=true;
    for (const auto& slot:ufc3::nx::kMediaVtable) {
        const uint32_t target=*memory->TranslateVirtual<rex::be<uint32_t>*>(slot.slot);
        auto* function=dispatcher->GetFunction(target);
        okay=(target==slot.target && function && REX_LOOKUP_FUNC(base,target)==function) && okay;
    }
    for (const auto& callback:ufc3::nx::kRecoveredMediaCallbacks)
        okay=(dispatcher->GetFunction(callback.target)==callback.body) && okay;
    const uint32_t scratch=memory->SystemHeapAlloc(512);
    if (!scratch) Stop("media method test allocation");
    const PPCContext saved=ctx;
    auto write=[&](uint32_t address,uint32_t value){*memory->TranslateVirtual<rex::be<uint32_t>*>(address)=value;};
    auto state_ok=[&]{return ctx.r1.u64==saved.r1.u64 && ctx.r13.u64==saved.r13.u64 &&
        !std::memcmp(&ctx.r14,&saved.r14,18*sizeof(ctx.r14));};
    std::array<uint8_t,512> expected{};
    MediaObservation observed{};
    media_observation=&observed;
    // Forwarding: this+72 -> backend; backend+64 -> interface vtable;
    // slot+20 -> real indirect call with this=backend+64 and arguments intact.
    memory->Fill(scratch,512,0xA5);
    const uint32_t object=scratch+32,backend=scratch+160,vtable=scratch+256;
    write(object+72,backend);write(backend+64,vtable);write(vtable+20,active_test->media_probe);
    std::memcpy(expected.data(),memory->TranslateVirtual(scratch),expected.size());
    ctx.r3.u32=object;ctx.r4.u32=0x13579BDF^worker;ctx.r5.u32=0x2468ACE0;
    __imp__sub_8300F720(ctx,base);
    okay=(observed.calls==1 && observed.object==backend+64 && observed.arg4==(0x13579BDF^worker) &&
          observed.arg5==0x2468ACE0 && ctx.r3.u32==0x54000001 && state_ok() &&
          !std::memcmp(expected.data(),memory->TranslateVirtual(scratch),expected.size())) && okay;
    // Secondary-interface thunk subtracts 16 and executes the unchanged
    // original QueryInterface. Match the original IID and require AddRef on
    // the adjusted object, exact output pointer, success and preserved canaries.
    ctx=saved;observed={};memory->Fill(scratch,512,0xA5);
    const uint32_t qi_vtable=scratch+160,iid=scratch+256,output=scratch+288;
    write(object,qi_vtable);write(qi_vtable+4,active_test->media_probe);
    std::memcpy(memory->TranslateVirtual(iid),memory->TranslateVirtual(0x8217E104),16);
    std::memcpy(expected.data(),memory->TranslateVirtual(scratch),expected.size());
    const rex::be<uint32_t> expected_object=object;
    std::memcpy(expected.data()+288,&expected_object,sizeof(expected_object));
    ctx.r3.u32=object+16;ctx.r4.u32=iid;ctx.r5.u32=output;
    __imp__sub_830102F0(ctx,base);
    okay=(observed.calls==1 && observed.object==object && ctx.r3.u32==0 && state_ok() &&
          !std::memcmp(expected.data(),memory->TranslateVirtual(scratch),expected.size())) && okay;
    // The analyzer shares the zero-return block between 83013D68 and the
    // old 83013D94 entry. Exercise both without entering the decoder branch.
    ctx=saved;memory->Fill(scratch,512,0xA5);
    *memory->TranslateVirtual<rex::be<uint16_t>*>(object+40)=2;
    write(object+52,100);
    std::memcpy(expected.data(),memory->TranslateVirtual(scratch),expected.size());
    for (uint32_t sample:{0u,49u,50u}) {
        ctx=saved;ctx.r3.u32=object;ctx.r4.u32=sample;
        __imp__sub_83013D68(ctx,base);
        okay=(ctx.r3.u32==0 && state_ok() &&
              !std::memcmp(expected.data(),memory->TranslateVirtual(scratch),expected.size())) && okay;
    }
    ctx=saved;ctx.r3.u32=0xA5A5A5A5;
    __imp__sub_83013D94(ctx,base);
    okay=(ctx.r3.u32==0 && state_ok()) && okay;
    media_observation=nullptr;ctx=saved;memory->SystemHeapFree(scratch);
    REXLOG_INFO("Original audio-interface vtable / 208 registered slots / backend forwarding / adjusted QueryInterface and AddRef / shared decoder return entry / memory and PPC state: {} (worker {})",okay?"PASS":"FAIL",worker);
    return okay;
}
