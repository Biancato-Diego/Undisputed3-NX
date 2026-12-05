// PPC outgoing arguments must belong to a reserved caller frame below SP.
// Keep this byte-level helper independent of the SDK for guarded-page tests.
struct StorageCallerFrame {
    static constexpr uint32_t kSize=0x100,kNinthOffset=0x54;
    uint32_t sp=0;
    std::array<uint8_t,kSize> previous{};
    bool Layout(uint64_t original_sp,uint32_t stack_low,uint32_t stack_high) {
        sp=0;
        if(original_sp>UINT32_MAX||original_sp<kSize||(original_sp&15)||
           stack_low>=stack_high||original_sp>stack_high)return false;
        const uint32_t candidate=uint32_t(original_sp)-kSize;
        if(candidate<=stack_low)return false;
        sp=candidate;return true;
    }
    void Enter(uint8_t* frame,uint32_t original_sp) {
        std::memcpy(previous.data(),frame,kSize);
        Put(frame,original_sp);
    }
    void Ninth(uint8_t* frame,uint32_t value) {Put(frame+kNinthOffset,value);}
    void Restore(uint8_t* frame) {std::memcpy(frame,previous.data(),kSize);}
private:
    static void Put(uint8_t* p,uint32_t value) {
        p[0]=uint8_t(value>>24);p[1]=uint8_t(value>>16);p[2]=uint8_t(value>>8);p[3]=uint8_t(value);
    }
};
