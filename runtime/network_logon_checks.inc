bool VerifyNetworkLogonImports(PPCContext& ctx,uint8_t* base,unsigned worker) {
    auto* memory=rex::Runtime::instance()->memory();const PPCContext saved=ctx;
    const uint32_t scratch=memory->SystemHeapAlloc(128);if(!scratch)Stop("logon scratch");
    memory->Fill(scratch,128,0xA5);unsigned checks=0;
    const uint32_t last_error=XThread::GetLastError();
    auto word=[&](uint32_t off){return memory->TranslateVirtual<rex::be<uint32_t>*>(scratch+off);};
    auto quad=[&](uint32_t off){return memory->TranslateVirtual<rex::be<uint64_t>*>(scratch+off);};
    auto preserved=[&]{return ctx.r1.u64==saved.r1.u64&&ctx.r13.u64==saved.r13.u64&&!std::memcmp(&ctx.r14,&saved.r14,18*sizeof(ctx.r14));};
    auto call=[&](const char* name){InvokeTitleImport(name,ctx,base);if(!preserved())Stop("logon callee-saved PPC state");return ctx.r3.u32;};
    auto check=[&](bool good,const char* message){++checks;if(!good)Stop(message);};
    ctx.r3.u32=scratch+16;check(call("XamGetExecutionId")==0,"logon execution info query");
    const uint32_t execution=*word(16);check(execution!=0,"logon execution info available");
    const uint32_t expected=*memory->TranslateVirtual<rex::be<uint32_t>*>(execution+12);
    check(expected==0x5451087D,"logon original XEX title ID");
    for(uint32_t caller:{0u,1u,2u,9u,UINT32_MAX}) {
        ctx.r3.u32=caller;ctx.r4.u32=2; // A stale, non-pointer r4 from the real call.
        check(call("XNetLogonGetTitleID")==expected,"logon actual title ID independent of caller and stale r4");
    }
    ctx.r3.u32=scratch+24;
    check(call("XNetLogonGetMachineID")==0x80151802&&*quad(24)==0,"logon no authenticated machine identity");
    for(uint32_t address:{0u,0xFFFFFFFCu}) {
        ctx.r3.u32=address;check(call("XNetLogonGetMachineID")==uint32_t(X_E_INVALIDARG),"logon invalid machine output rejected");
    }
    // Run the exact original routine that faulted at LR823CE7D4. It queries
    // TitleID before checking the online-only XUID, then returns NO_SUCH_USER
    // through its own cleanup path, without entering the online enumerator.
    for(uint32_t user:{0u,4u}) {
        ctx.r3.u32=user;ctx.r4.u32=2;ctx.r5.u32=0x40000000;ctx.r6.u32=64;
        ctx.r7.u32=scratch+40;ctx.r8.u32=scratch+44;ctx.lr=0x82F5FC28;
        __imp__sub_823CE7A8(ctx,base);
        check(ctx.r3.u32==(user==0?X_ERROR_NO_SUCH_USER:X_ERROR_INVALID_PARAMETER)&&
              ctx.lr==0x82F5FC28&&preserved()&&*word(40)==0xA5A5A5A5&&*word(44)==0xA5A5A5A5,
              "original menu enumeration returns offline or invalid user without output publication");
    }
    check(XThread::GetLastError()==last_error,"logon preserves guest last error");
    for(uint32_t off:{0u,12u,20u,32u,36u,48u,124u})check(*word(off)==0xA5A5A5A5,"logon output memory canary");
    ctx=saved;memory->SystemHeapFree(scratch);
    REXLOG_INFO("Bound XNet logon queries / real XEX title ID / no authenticated machine / original 823CE7A8 offline menu path / PPC and output canaries: PASS (worker {}, {} checks)",worker,checks);
    return true;
}
