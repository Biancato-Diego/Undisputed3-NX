uint32_t scene_comparator_probe=0;
struct SceneComparatorObservation {
    uint32_t calls=0,object=0,arg4=0,key=0,arg6=0,target=0;
    uint64_t result=0;
};
thread_local SceneComparatorObservation* scene_comparator_observation=nullptr;
void SceneComparatorProbe(PPCContext& ctx,uint8_t*) {
    auto* seen=scene_comparator_observation;if(!seen)Stop("scene comparator unexpected probe");
    ++seen->calls;seen->object=ctx.r3.u32;seen->arg4=ctx.r4.u32;
    seen->key=ctx.r5.u32;seen->arg6=ctx.r6.u32;seen->target=ctx.ctr.u32;
    ctx.r3.u64=seen->result;
}
bool RegisterSceneCallbacks(rex::runtime::FunctionDispatcher& dispatcher) {
    for(const auto& callback:ufc3::nx::kRecoveredSceneCallbacks)
        if(dispatcher.GetFunction(callback.target)||!dispatcher.SetFunction(callback.target,callback.body))return false;
    return true;
}
bool VerifySceneCallbacks(PPCContext& ctx,uint8_t* base,unsigned worker) {
    auto* runtime=rex::Runtime::instance();auto* memory=runtime->memory();auto* dispatcher=runtime->function_dispatcher();
    if(!scene_comparator_probe)Stop("scene comparator probe unavailable");
    unsigned cases=0;
    for(const auto& slot:ufc3::nx::kSceneVtable) {
        const uint32_t target=*memory->TranslateVirtual<rex::be<uint32_t>*>(slot.slot);
        auto* function=dispatcher->GetFunction(target);
        if(target!=slot.target||!function||REX_LOOKUP_FUNC(base,target)!=function)Stop("scene original vtable mapping");
    }
    for(const auto& callback:ufc3::nx::kRecoveredSceneCallbacks)
        if(dispatcher->GetFunction(callback.target)!=callback.body)Stop("scene recovered callback mapping");
    const PPCContext saved=ctx;const uint32_t scratch=memory->SystemHeapAlloc(8192);
    if(!scratch)Stop("scene comparator scratch");memory->Fill(scratch,8192,0xA5);
    const uint32_t object=scratch+32,key=scratch+7000,arg4=scratch+6800,arg6=scratch+7200;
    auto* bytes=memory->TranslateVirtual(scratch);
    auto write=[&](uint32_t address,uint32_t value){*memory->TranslateVirtual<rex::be<uint32_t>*>(address)=value;};
    // Only the selected slot is callable: an incorrect type calculation cannot
    // pass by hitting another slot with the same probe function.
    for(unsigned type=0;type<256;++type)write(object+(type+17)*16,0);
    std::array<uint8_t,8192> expected{};SceneComparatorObservation observed{};
    scene_comparator_observation=&observed;
    for(unsigned type=0;type<256;++type) {
        const uint32_t slot=object+(type+17)*16;write(slot,scene_comparator_probe);bytes[7001]=uint8_t(type);
        std::memcpy(expected.data(),bytes,expected.size());
        for(uint64_t result:{uint64_t(0),UINT64_MAX}) {
            ctx=saved;ctx.r3.u32=object;ctx.r4.u32=arg4;ctx.r5.u32=key;ctx.r6.u32=arg6;ctx.lr=0x82F5FC28;
            observed={};observed.result=result;
            REX_LOOKUP_FUNC(base,0x8305D1A0)(ctx,base);
            if(observed.calls!=1||observed.object!=object||observed.arg4!=arg4||observed.key!=key||
               observed.arg6!=arg6||observed.target!=scene_comparator_probe||ctx.r3.u64!=result||
               ctx.lr!=0x82F5FC28||ctx.r1.u64!=saved.r1.u64||ctx.r13.u64!=saved.r13.u64||
               std::memcmp(&ctx.r14,&saved.r14,18*sizeof(ctx.r14))||std::memcmp(expected.data(),bytes,expected.size()))
                Stop("scene original resource comparator dispatch or PPC/memory canary");
            ++cases;
        }
        write(slot,0);
    }
    scene_comparator_observation=nullptr;ctx=saved;memory->SystemHeapFree(scratch);
    REXLOG_INFO("Original scene/resource callbacks / 19 scene vtable slots / resource comparator all256 key types and tail return / exact arguments / PPC and memory canaries: PASS (worker {}, {} cases)",worker,cases);
    return true;
}
