// The serializer above is the isolated SDK XStaticAchievementEnumerator.
namespace {
bool AchievementOutput(uint32_t address) {
    if(!address||address>UINT32_MAX-3)return false;
    auto* memory=REX_KERNEL_MEMORY();auto* heap=memory->LookupHeap(address);
    return heap&&memory->LookupHeap(address+3)==heap&&
        heap->QueryRangeAccess(address,address+3)==rex::memory::PageAccess::kReadWrite;
}
}
namespace rex::kernel::xam {
u32 XamUserCreateAchievementEnumerator_entry(u32 title_id,u32 user,u64 xuid,u32 flags,
                                           u32 offset,u32 count,mapped_u32 bytes,mapped_u32 handle) {
    using namespace rex::system;
    if(!count||count>4096||!AchievementOutput(bytes.guest_address())||
       !AchievementOutput(handle.guest_address()))return X_ERROR_INVALID_PARAMETER;
    auto* ks=REX_KERNEL_STATE();
    if(user>=4)return X_ERROR_INVALID_PARAMETER;
    if(user|| (xuid&&xuid!=ks->user_profile()->xuid()))return X_ERROR_NO_SUCH_USER;
    if(title_id&&title_id!=ks->title_id())return X_ERROR_INVALID_PARAMETER;
    const uint32_t item_size=36+((flags&7)?464:0);
    auto values=ks->loaded_achievements();
    if(values.empty()){
        const auto db=ks->title_xdbf();
        if(!db.is_valid())return X_ERROR_FILE_NOT_FOUND;
        const auto language=db.GetExistingLanguage(static_cast<XLanguage>(REXCVAR_GET(user_language)));
        for(const auto& row:db.GetAchievements()){
            AchievementInfo info{};info.id=row.id;info.image_id=row.image_id;
            info.gamerscore=row.gamerscore;info.flags=row.flags;
            info.label=db.GetStringTableEntry(language,row.label_id);
            info.description=db.GetStringTableEntry(language,row.description_id);
            info.unachieved_description=db.GetStringTableEntry(language,row.unachieved_id);
            values.push_back(std::move(info));
        }
    }
    auto e=rex::system::make_object<XStaticAchievementEnumerator>(ks,count,flags);
    auto result=e->Initialize(user,0xFB,0xB000A,0xB000B,0);
    if(XFAILED(result)){e->ReleaseHandle();return result;}
    for(size_t i=std::min<size_t>(offset,values.size());i<values.size();++i){
        const auto& info=values[i];
        XStaticAchievementEnumerator::AchievementDetails item{
            info.id,rex::string::to_utf16(info.label),rex::string::to_utf16(info.description),
            rex::string::to_utf16(info.unachieved_description),info.image_id,info.gamerscore,
            {0,0},info.flags&~0x30000u};
        size_t string_bytes=0;
        if(flags&1)string_bytes+=(item.label.size()+1)*2;
        if(flags&2)string_bytes+=(item.description.size()+1)*2;
        if(flags&4)string_bytes+=(item.unachieved.size()+1)*2;
        if(string_bytes>464){e->ReleaseHandle();return X_ERROR_INSUFFICIENT_BUFFER;}
        const uint64_t time=ks->GetAchievementUnlockTime(info.id);
        if(time){item.flags|=0x10000;item.unlock_time.unk_0=uint32_t(time);item.unlock_time.unk_4=uint32_t(time>>32);}
        e->AppendItem(std::move(item));
    }
    *bytes=item_size*count;*handle=e->handle();
    REXKRNL_INFO("Local achievement enumerator: title={:08X} user={} flags={:08X} offset={} count={} records={} bytes={}",
        ks->title_id(),uint32_t(user),uint32_t(flags),uint32_t(offset),uint32_t(count),
        values.size()-std::min<size_t>(offset,values.size()),item_size*count);
    return X_ERROR_SUCCESS;
}
}
// SDK 0.10's generic translator truncates u64: the explicit XUID uses all of r5.
REX_HOOK_RAW(__imp__XamUserCreateAchievementEnumerator) {
    using A=rex::ppc::ArgTranslator;
    ctx.r3.u64=rex::kernel::xam::XamUserCreateAchievementEnumerator_entry(
        ctx.r3.u32,ctx.r4.u32,ctx.r5.u64,ctx.r6.u32,ctx.r7.u32,ctx.r8.u32,
        A::GetValue<mapped_u32>(ctx,base,6),A::GetValue<mapped_u32>(ctx,base,7));
}
