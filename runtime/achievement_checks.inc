#include <rex/string.h>
bool VerifyAchievementImports(PPCContext& ctx,uint8_t* base,unsigned worker) {
    auto* ks=rex::Runtime::instance()->kernel_state();auto* memory=rex::Runtime::instance()->memory();
    const PPCContext saved=ctx;const auto db=ks->title_xdbf();
    if(!db.is_valid())Stop("achievement original XDBF missing");
    const auto rows=db.GetAchievements();if(rows.size()!=39)Stop("achievement original table differs");
    const uint32_t scratch=memory->SystemHeapAlloc(0xA000);if(!scratch)Stop("achievement scratch");
    auto* data=memory->TranslateVirtual(scratch);unsigned cases=0;
    auto word=[&](uint32_t off){return memory->TranslateVirtual<rex::be<uint32_t>*>(scratch+off);};
    auto invoke=[&](const char* name){InvokeTitleImport(name,ctx,base);if(ctx.r1.u64!=saved.r1.u64||ctx.r13.u64!=saved.r13.u64||std::memcmp(&ctx.r14,&saved.r14,18*sizeof(ctx.r14)))Stop("achievement PPC state");return ctx.r3.u32;};
    auto require=[&](bool good,const char* why){if(!good)Stop(why);};
    auto create=[&](uint32_t user,uint64_t xuid,uint32_t flags,uint32_t offset,uint32_t count){
        ctx.r3.u32=ks->title_id();ctx.r4.u32=user;ctx.r5.u64=xuid;ctx.r6.u32=flags;
        ctx.r7.u32=offset;ctx.r8.u32=count;ctx.r9.u32=scratch+64;ctx.r10.u32=scratch+68;
        return invoke("XamUserCreateAchievementEnumerator");
    };
    for(uint32_t flags:{0u,7u,0xFFFFFFFFu})for(uint32_t offset:{0u,2u,38u,39u})for(uint32_t count:{1u,64u}) {
        memory->Fill(scratch,0xA000,0xA5);
        require(create(0,count==1?ks->user_profile()->xuid():0,flags,offset,count)==0,"achievement create");
        const uint32_t size=*word(64),handle=*word(68);
        require(size==count*(flags&7?500:36)&&*word(60)==0xA5A5A5A5&&*word(72)==0xA5A5A5A5,"achievement buffer extent and output canaries");
        auto enumerate=[&](uint32_t capacity,uint32_t ov){ctx.r3.u32=handle;ctx.r4.u32=0;ctx.r5.u32=scratch+512;ctx.r6.u32=capacity;ctx.r7.u32=scratch+80;ctx.r8.u32=ov;return invoke("XamEnumerate");};
        require(enumerate(1,0)==X_ERROR_INSUFFICIENT_BUFFER&&*word(512)==0xA5A5A5A5&&*word(80)==0xA5A5A5A5,"achievement short buffer must not consume");
        size_t used=offset;
        for(;;){
            memory->Fill(scratch+512,size,0xA5);const uint32_t result=enumerate(size,0),n=*word(80);
            if(used>=rows.size()){require(result==X_ERROR_NO_MORE_FILES&&!n,"achievement exhaustion");break;}
            require(result==0&&n==std::min<size_t>(count,rows.size()-used),"achievement page count");
            for(unsigned i=0;i<n;++i){
                const auto& row=rows[used+i];const uint32_t pos=512+i*36;
                require(*word(pos)==uint32_t(row.id)&&*word(pos+16)==uint32_t(row.image_id)&&*word(pos+20)==uint32_t(row.gamerscore),"achievement original IDs and score");
                const uint64_t time=ks->GetAchievementUnlockTime(row.id);
                require(*word(pos+24)==uint32_t(time)&&*word(pos+28)==uint32_t(time>>32)&&*word(pos+32)==((uint32_t(row.flags)&~0x30000u)|(time?0x10000u:0)),"achievement real local unlock flags and timestamp");
                const uint16_t ids[]={row.label_id,row.description_id,row.unachieved_id};
                for(unsigned j=0;j<3;++j){
                    const uint32_t ptr=*word(pos+4+j*4);
                    if(!(flags&(1u<<j))){require(!ptr,"achievement disabled text pointer");continue;}
                    require(ptr>=scratch+512+count*36&&ptr<scratch+512+size,"achievement text pointer range");
                    // Compare against the title XDBF in the configured fallback language.
                    const auto language=db.GetExistingLanguage(XLanguage(REXCVAR_GET(user_language)));
                    const auto text=rex::string::to_utf16(db.GetStringTableEntry(language,ids[j]));
                    require(uint64_t(ptr)+(text.size()+1)*2<=uint64_t(scratch)+512+size,"achievement UTF16 extent");
                    auto* actual=memory->TranslateVirtual<rex::be<uint16_t>*>(ptr);
                    for(size_t k=0;k<text.size();++k)require(uint16_t(actual[k])==uint16_t(text[k]),"achievement original UTF16 text");
                    require(uint16_t(actual[text.size()])==0,"achievement text terminator");
                }
            }
            require(*word(508)==0xA5A5A5A5&&*word(512+size)==0xA5A5A5A5,"achievement payload canaries");used+=n;
        }
        ctx.r3.u32=handle;require(invoke("NtClose")==0,"achievement handle close");++cases;
    }
    for(uint32_t user:{1u,4u}){
        memory->Fill(scratch,128,0xA5);require(create(user,0,7,0,64)==(user==1?X_ERROR_NO_SUCH_USER:X_ERROR_INVALID_PARAMETER),"achievement unoccupied or invalid user");
        require(*word(64)==0xA5A5A5A5&&*word(68)==0xA5A5A5A5,"achievement invalid user output preservation");++cases;
    }
    require(create(0,ks->user_profile()->xuid()^0x100000000ull,7,0,64)==X_ERROR_NO_SUCH_USER,"achievement full XUID mismatch");++cases;
    require(create(0,0,7,0,0)==X_ERROR_INVALID_PARAMETER&&create(0,0,7,0,UINT32_MAX)==X_ERROR_INVALID_PARAMETER,"achievement zero count and overflow rejection");++cases;
    ctx=saved;memory->SystemHeapFree(scratch);
    REXLOG_INFO("Bound achievement enumeration / 39 original XDBF records / actual local XUID / BE fields and UTF16 / flags and page offsets / short buffer and exhaustion / no fabricated unlocks / PPC and canaries: PASS (worker {}, {} cases)",worker,cases);
    return true;
}
