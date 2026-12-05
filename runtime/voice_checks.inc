// The original SDK exposes no active voice process or headset and denies
// creation. This is separate from the game's existing XAudio/XMA playback.
bool VerifyVoiceImports(PPCContext& ctx,uint8_t* base,unsigned worker) {
    auto* memory=rex::Runtime::instance()->memory();const PPCContext saved=ctx;
    const uint32_t scratch=memory->SystemHeapAlloc(64);if(!scratch)Stop("voice scratch");
    memory->Fill(scratch,64,0xA5);unsigned checks=0;
    const uint32_t last_error=XThread::GetLastError();
    auto word=[&](uint32_t off){return memory->TranslateVirtual<rex::be<uint32_t>*>(scratch+off);};
    auto call=[&](const char* name){InvokeTitleImport(name,ctx,base);if(ctx.r1.u64!=saved.r1.u64||ctx.r13.u64!=saved.r13.u64||std::memcmp(&ctx.r14,&saved.r14,18*sizeof(ctx.r14)))Stop("voice callee-saved PPC state");return ctx.r3.u64;};
    auto check=[&](bool good,const char* message){++checks;if(!good)Stop(message);};
    ctx.r3.u64=UINT64_MAX;check(call("XamVoiceIsActiveProcess")==0,"voice process inactive");
    ctx.r3.u32=0;check(call("XamVoiceHeadsetPresent")==0,"voice no headset");
    ctx.r3.u32=0;ctx.r4.u32=0xF;ctx.r5.u32=scratch+16;
    check(call("XamVoiceCreate")==5&&*word(16)==0,"voice create denied with null output");
    ctx.r3.u32=0;check(call("XamVoiceClose")==0,"voice close null");
    check(call("XamVoiceIsActiveProcess")==0,"voice remains inactive after denied creation");
    check(XThread::GetLastError()==last_error,"voice preserves guest last error");
    for(uint32_t off:{0u,12u,20u,60u})check(*word(off)==0xA5A5A5A5,"voice output memory canary");
    ctx=saved;memory->SystemHeapFree(scratch);
    REXLOG_INFO("Bound original SDK voice group / inactive process / no headset / denied creation and null output / close / last-error and PPC canaries: PASS (worker {}, {} checks)",worker,checks);
    return true;
}
