bool VerifyTextConversions(PPCContext& ctx,uint8_t* base,unsigned worker) {
    auto* memory=rex::Runtime::instance()->memory();
    const PPCContext saved=ctx;
    const uint32_t scratch=memory->SystemHeapAlloc(1024);
    if (!scratch) Stop("text conversion scratch");
    struct Case {
        bool to_unicode;std::vector<uint8_t> narrow;std::vector<uint16_t> wide;
        uint32_t source_bytes,capacity;bool null_source,null_destination,count;
        std::vector<uint16_t> expected_wide;std::vector<uint8_t> expected_narrow;
        uint32_t written,status;
    };
    const Case cases[]={
        {true,{'S','T','A','R','T'},{},5,10,false,false,false,{'S','T','A','R','T'},{},10,X_STATUS_SUCCESS},
        {true,{'S','T','A','R','T'},{},5,6,false,false,true,{'S','T','A'},{},6,X_STATUS_SUCCESS},
        {true,{0,0x7F,0x80,0xE9,0xFF},{},5,10,false,false,true,{0,0x7F,0x80,0xE9,0xFF},{},10,X_STATUS_SUCCESS},
        {true,{'A','B','C','D','E'},{},5,9,false,false,true,{'A','B','C','D'},{},8,X_STATUS_SUCCESS},
        {true,{},{},0,16,true,false,true,{},{},0,X_STATUS_SUCCESS},
        {true,{'A'},{},1,0,false,true,true,{},{},0,X_STATUS_SUCCESS},
        {true,{},{},5,10,true,false,true,{},{},0,X_STATUS_INVALID_PARAMETER},
        {true,{'A'},{},1,2,false,true,true,{},{},0,X_STATUS_INVALID_PARAMETER},
        {false,{}, {'S','T','A','R','T'},10,5,false,false,true,{}, {'S','T','A','R','T'},5,X_STATUS_SUCCESS},
        {false,{}, {0,0x7F,0x80,0xE9,0x100,0x20AC,0xD800,0xDC00},16,8,false,false,true,{}, {0,0x7F,0x80,0xE9,'?','?','?','?'},8,X_STATUS_SUCCESS},
        {false,{}, {'A','B','C','D','E'},9,8,false,false,true,{}, {'A','B','C','D'},4,X_STATUS_SUCCESS},
        {false,{}, {'S','T','A','R','T'},10,3,false,false,true,{}, {'S','T','A'},3,X_STATUS_SUCCESS},
        {false,{}, {'A','B'},4,2,false,false,false,{}, {'A','B'},2,X_STATUS_SUCCESS},
        {false,{}, {},0,16,true,false,true,{},{},0,X_STATUS_SUCCESS},
        {false,{}, {'A'},2,0,false,true,true,{},{},0,X_STATUS_SUCCESS},
        {false,{}, {},2,1,true,false,true,{},{},0,X_STATUS_INVALID_PARAMETER},
        {false,{}, {'A'},2,1,false,true,true,{},{},0,X_STATUS_INVALID_PARAMETER},
    };
    bool okay=true;
    for (const auto& item:cases) {
        ctx=saved;memory->Fill(scratch,1024,0xA5);
        const uint32_t source=scratch+128,destination=scratch+512,count=scratch+16;
        if (item.to_unicode) {
            if (!item.narrow.empty()) std::memcpy(memory->TranslateVirtual(source),item.narrow.data(),item.narrow.size());
        } else {
            for (size_t i=0;i<item.wide.size();++i)
                *memory->TranslateVirtual<rex::be<uint16_t>*>(source+uint32_t(i*2))=item.wide[i];
        }
        std::array<uint8_t,1024> expected{};
        std::memcpy(expected.data(),memory->TranslateVirtual(scratch),expected.size());
        if (item.status==X_STATUS_SUCCESS) {
            for (size_t i=0;i<item.expected_wide.size();++i) {
                const rex::be<uint16_t> unit=item.expected_wide[i];
                std::memcpy(expected.data()+512+i*2,&unit,2);
            }
            if (!item.expected_narrow.empty()) std::memcpy(expected.data()+512,item.expected_narrow.data(),item.expected_narrow.size());
            if (item.count) {const rex::be<uint32_t> bytes=item.written;std::memcpy(expected.data()+16,&bytes,4);}
        }
        ctx.r3.u32=item.null_destination?0:destination;ctx.r4.u32=item.capacity;
        ctx.r5.u32=item.count?count:0;ctx.r6.u32=item.null_source?0:source;ctx.r7.u32=item.source_bytes;
        InvokeTitleImport(item.to_unicode?"RtlMultiByteToUnicodeN":"RtlUnicodeToMultiByteN",ctx,base);
        okay=(ctx.r3.u32==item.status && ctx.r1.u64==saved.r1.u64 && ctx.r13.u64==saved.r13.u64 &&
              !std::memcmp(&ctx.r14,&saved.r14,18*sizeof(ctx.r14)) &&
              !std::memcmp(expected.data(),memory->TranslateVirtual(scratch),expected.size())) && okay;
    }
    ctx=saved;memory->SystemHeapFree(scratch);
    REXLOG_INFO("Bound single-byte UTF16 conversion group / ASCII and SDK byte profile / truncation / odd lengths / optional counts / null buffers / full canaries and PPC state: {} (worker {}, 17 cases)",okay?"PASS":"FAIL",worker);
    return okay;
}
