// GCC warns about partial vector construction in these SDK shuffles at O2.
// Exercise the actual ARM implementation with raw bits, including NaN payloads.
template<int Mask> [[gnu::noinline]] simde__m128 ProbePermute(simde__m128 a) {
    return simde_mm_permute_ps(a,Mask);
}
template<int Mask> [[gnu::noinline]] simde__m128 ProbeInsert(simde__m128 a,simde__m128 b) {
    return simde_mm_insert_ps(a,b,Mask);
}
bool VerifyOptimizedVectorShuffles(unsigned worker) {
    constexpr std::array<std::array<uint32_t,4>,5> patterns{{
        {0,0,0,0},{1,2,4,8},{0x3F800000,0xC0000000,0x40400000,0x80000000},
        {0x7FC12345,0x7F812345,0xFFC98765,0xFFFFFFFF},
        {0x89ABCDEF,0x01234567,0xFEDCBA98,0x76543210},
    }};
    struct PermuteCase {int mask;simde__m128(*function)(simde__m128);};
    struct InsertCase {int mask;simde__m128(*function)(simde__m128,simde__m128);};
    const PermuteCase permutations[]={{0xE4,ProbePermute<0xE4>},{0x1B,ProbePermute<0x1B>},
                                     {0xAA,ProbePermute<0xAA>},{0x39,ProbePermute<0x39>}};
    const InsertCase insertions[]={{0x10,ProbeInsert<0x10>},{0xF3,ProbeInsert<0xF3>},
                                   {0x8C,ProbeInsert<0x8C>},{0x47,ProbeInsert<0x47>}};
    bool okay=true;
    for (size_t p=0;p<patterns.size();++p) {
        simde__m128 a,b;
        std::memcpy(&a,patterns[p].data(),16);
        const auto& other=patterns[(p+1)%patterns.size()];std::memcpy(&b,other.data(),16);
        for(const auto& test:permutations) {
            const auto value=test.function(a);
            std::array<uint32_t,4> actual{},expected{};std::memcpy(actual.data(),&value,16);
            for(unsigned i=0;i<4;++i)expected[i]=patterns[p][(test.mask>>(2*i))&3];
            okay=(actual==expected)&&okay;
        }
        for(const auto& test:insertions) {
            const auto value=test.function(a,b);
            std::array<uint32_t,4> actual{},expected=patterns[p];std::memcpy(actual.data(),&value,16);
            expected[(test.mask>>4)&3]=other[(test.mask>>6)&3];
            for(unsigned i=0;i<4;++i)if(test.mask&(1<<i))expected[i]=0;
            okay=(actual==expected)&&okay;
        }
        okay=(!std::memcmp(&a,patterns[p].data(),16)&&!std::memcmp(&b,other.data(),16))&&okay;
    }
    REXLOG_INFO("Optimized SDK vector shuffle/insert / ARM code / identity and lane selection / zero masks / raw NaN payloads: {} (worker {}, 40 cases)",okay?"PASS":"FAIL",worker);
    return okay;
}
