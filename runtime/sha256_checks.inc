// Known digests are generated independently with Python hashlib.
bool VerifySha256Imports(PPCContext& ctx,uint8_t* base,unsigned worker) {
    auto* memory=rex::Runtime::instance()->memory();const PPCContext saved=ctx;
    constexpr uint32_t extent=2048,state=64,output=256,input=512;
    const uint32_t scratch=memory->SystemHeapAlloc(extent);if(!scratch)Stop("SHA256 scratch");
    auto* bytes=memory->TranslateVirtual(scratch);
    struct Case {unsigned size;const char* digest;};
    constexpr Case fixtures[]={
        {0,"e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855"},
        {3,"ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad"},
        {1,"e7cf46a078fed4fafd0b5e3aff144802b853f8ae459a4f0c14add3314b7cc3a6"},
        {55,"2900465fcb533e05a158fd2b3be0e5e3b03740d83060aa3580e0d98a96bf2384"},
        {56,"31454ff48ef36af2f08fd511bdc37d9d5855ac23e992e5ff5445cb6b7674a674"},
        {63,"5f6401b96532c36de4e65beec0409b69b1d181864c8009b7a04f43e5d56350d1"},
        {64,"94eb5de4943613fd048dc93393ab06877405faa39c11f53e9386083339833e7e"},
        {65,"fc518669b6eb4b4dd91827ecacef86689c725bd5bab888fd3b26dbb196eec954"},
        {127,"0fe729ff19257bd6fec853acc2ea355f6b34b58e6c0f684c3e188fcdfcd9baae"},
        {128,"0aedd4856f8eba0963627336ad5144a9a7dbe12498e6066f0165fc97d8ddee4c"},
        {129,"4f1757ae4bffbae86d775b831765b75af154d52f7deaa46dd378051a2d3ad57f"},
        {1024,"ffbad8f947474cfdd5b2bb22d7e0bf5ee8ba2b7af859d0c2bb28622db6a4be47"},
    };
    auto invoke=[&](const char* name){
        const PPCContext before=ctx;InvokeTitleImport(name,ctx,base);
        if(std::memcmp(&before,&ctx,sizeof(ctx)))Stop("SHA256 import changed PPC context");
    };
    auto hex=[](char c){return uint8_t(c<='9'?c-'0':c-'a'+10);};
    unsigned cases=0;
    for(const auto& item:fixtures)for(unsigned capacity:{0u,1u,16u,31u,32u,40u}) {
        memory->Fill(scratch,extent,0xA5);
        for(unsigned i=0;i<item.size;++i)bytes[input+i]=item.size==3?uint8_t("abc"[i]):uint8_t(i*37+11);
        std::array<uint8_t,extent> original{};std::memcpy(original.data(),bytes,extent);
        std::array<uint8_t,32> digest{};
        for(unsigned i=0;i<32;++i)digest[i]=uint8_t(hex(item.digest[i*2])*16+hex(item.digest[i*2+1]));
        ctx.r3.u32=scratch+state;invoke("XeCryptSha256Init");
        // Exercise an empty update, one-byte start, and crossings of block/pad boundaries.
        ctx.r3.u32=scratch+state;ctx.r4.u32=0;ctx.r5.u32=0;invoke("XeCryptSha256Update");
        unsigned used=0,part=0;constexpr unsigned chunks[]={1,54,1,7,64,13};
        while(used<item.size){
            const unsigned n=std::min<unsigned>(item.size-used,chunks[part++%6]);
            ctx.r3.u32=scratch+state;ctx.r4.u32=scratch+input+used;ctx.r5.u32=n;invoke("XeCryptSha256Update");used+=n;
            if(uint32_t(*memory->TranslateVirtual<rex::be<uint32_t>*>(scratch+state))!=used)Stop("SHA256 BE byte count");
        }
        ctx.r3.u32=scratch+state;ctx.r4.u32=capacity?scratch+output:0;ctx.r5.u32=capacity;invoke("XeCryptSha256Final");
        const unsigned written=std::min(capacity,32u);
        if(std::memcmp(bytes+output,digest.data(),written)||std::memcmp(bytes+state+36,digest.data(),32))Stop("SHA256 digest or state differs from golden vector");
        for(unsigned i=0;i<extent;++i)
            if(!(i>=state&&i<state+100)&&!(i>=output&&i<output+written)&&bytes[i]!=original[i])Stop("SHA256 memory canary");
        ++cases;
    }
    ctx=saved;memory->SystemHeapFree(scratch);
    REXLOG_INFO("Bound SHA256 Init/Update/Final / known digests / split block and padding boundaries / BE state / truncated output / empty input / PPC and memory canaries: PASS (worker {}, {} cases)",worker,cases);
    return true;
}
