bool VerifyLocalGameContext(PPCContext& ctx,uint8_t* base,unsigned worker) {
    const PPCContext saved=ctx;auto* memory=rex::Runtime::instance()->memory();
    const uint32_t scratch=memory->SystemHeapAlloc(256);if(!scratch)Stop("local context scratch");
    memory->Fill(scratch,256,0xA5);
    auto put=[&](unsigned offset,uint32_t value){*memory->TranslateVirtual<rex::be<uint32_t>*>(scratch+offset)=value;};
    put(0,0);put(16,0xF0730000+worker);put(20,11);
    unsigned cases=0;bool okay=true;
    auto call=[&](uint32_t message,uint32_t address,uint32_t length,uint32_t expected) {
        const std::array<uint8_t,256> before=[&]{std::array<uint8_t,256> b;std::memcpy(b.data(),memory->TranslateVirtual(scratch),256);return b;}();
        ctx.r3.u32=0xFB;ctx.r4.u32=message;ctx.r5.u32=0;ctx.r6.u32=address;ctx.r7.u32=length;
        InvokeTitleImport("XMsgStartIORequest",ctx,base);++cases;
        okay=ctx.r3.u32==expected && !std::memcmp(before.data(),memory->TranslateVirtual(scratch),256) && okay;
    };
    call(0xB0006,scratch,24,0);put(20,22);call(0xB0006,scratch,0,0);
    put(20,4);put(24,scratch+64);put(64,0x1234ABCD);call(0xB0007,scratch,28,0);
    put(20,0);put(24,0);call(0xB0007,scratch,28,0);
    call(0xB0006,scratch,28,0x80070057);put(0,4);call(0xB0006,scratch,24,0x80070057);
    put(0,0);call(0xB0006,0,24,0x80070057);put(20,4097);call(0xB0007,scratch,28,0x80070057);
    okay=okay&&cases==8;memory->SystemHeapFree(scratch);ctx=saved;
    REXLOG_INFO("Local XGI context/property / valid updates / empty property / invalid length, user, pointer, size / unchanged payload: {} (worker {}, 8 cases)",okay?"PASS":"FAIL",worker);
    return okay;
}
