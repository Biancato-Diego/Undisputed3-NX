bool VerifyRtlMemory(PPCContext& ctx, uint8_t* base, unsigned worker) {
    auto* memory=rex::Runtime::instance()->memory();
    const uint32_t scratch=memory->SystemHeapAlloc(1024);
    if (!scratch) Stop("RTL memory test allocation");
    auto* bytes=memory->TranslateVirtual(scratch);
    bool okay=true;
    const uint64_t sp=ctx.r1.u64,pcr=ctx.r13.u64;
    unsigned cases=0;
    for (uint32_t length : {0u,4u,12u,800u}) for (uint32_t pattern : {0u,0xFFFFFFFFu,0x80000000u,0x12345678u,0x01020304u}) {
        memory->Fill(scratch,1024,0xA5);
        ctx.r3.u32=scratch+32; ctx.r4.u32=length; ctx.r5.u32=pattern;
        InvokeTitleImport("RtlFillMemoryUlong",ctx,base);
        for (uint32_t i=0;i<1024;++i) {
            const uint8_t expected=i>=32 && i<32+length ? uint8_t(pattern>>(24-8*((i-32)%4))) : 0xA5;
            okay=(bytes[i]==expected) && okay;
        }
        ctx.r3.u32=scratch+32; ctx.r4.u32=length; ctx.r5.u32=pattern;
        InvokeTitleImport("RtlCompareMemoryUlong",ctx,base);
        okay=(ctx.r3.u32==length) && okay;
        if (length) {
            const uint32_t mismatch=(length/8)&~3u;
            bytes[32+mismatch]^=0x80;
            ctx.r3.u32=scratch+32; ctx.r4.u32=length; ctx.r5.u32=pattern;
            InvokeTitleImport("RtlCompareMemoryUlong",ctx,base);
            okay=(ctx.r3.u32==mismatch) && okay;
            bytes[32+mismatch]^=0x80;
        }
        for (uint32_t i=0;i<32;++i) okay=(bytes[i]==0xA5 && bytes[832+i]==0xA5) && okay;
        okay=(ctx.r1.u64==sp && ctx.r13.u64==pcr) && okay;
        ++cases;
    }
    for (auto invalid : {std::pair<uint32_t,uint32_t>{scratch+33,4}, {scratch+32,7}}) {
        ctx.r3.u32=invalid.first;ctx.r4.u32=invalid.second;ctx.r5.u32=0;
        InvokeTitleImport("RtlCompareMemoryUlong",ctx,base);
        okay=(ctx.r3.u32==0) && okay;
    }
    memory->SystemHeapFree(scratch);
    REXLOG_INFO("Bound RTL memory fill/compare group / big-endian pattern / prefix byte count / mismatch / alignment / zero length / canaries: {} (worker {}, {} cases)",okay ? "PASS":"FAIL",worker,cases);
    return okay;
}
