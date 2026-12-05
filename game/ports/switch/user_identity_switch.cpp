// One local SDK profile. No online identity, subscription or privilege is
// manufactured; invalid/unoccupied user slots remain distinguishable.
#include <rex/hook.h>
#include <rex/kernel/xam/private.h>
#include <rex/system/kernel_state.h>
#include <rex/system/xam/user_profile.h>
#include <rex/system/xio.h>
#include <rex/types.h>
#include <algorithm>
#include <cstring>

namespace {
bool Writable(uint32_t address, uint32_t bytes) {
    if (!address || !bytes || uint64_t(address) + bytes > 0x100000000ull) return false;
    auto* memory = REX_KERNEL_MEMORY();
    auto* heap = memory->LookupHeap(address);
    return heap && memory->LookupHeap(address + bytes - 1) == heap &&
           heap->QueryRangeAccess(address, address + bytes - 1) == rex::memory::PageAccess::kReadWrite;
}
struct SigninInfo {
    rex::be<uint64_t> xuid;
    rex::be<uint32_t> flags, state, guest_number, sponsor;
    char name[16];
};
static_assert(sizeof(SigninInfo) == 40);
}

namespace rex::kernel::xam {
i32 XamUserGetXUID_entry(u32 user, u32 mask, mapped_u64 output) {
    if (!Writable(output.guest_address(), 8)) return X_E_INVALIDARG;
    *output = 0;
    if (user >= 4 || !(mask == 1 || mask == 2 || mask == 3 || mask == 4 || mask == 7)) return X_E_INVALIDARG;
    if (user != 0 || !(uint32_t(mask) & 1)) return X_E_NO_SUCH_USER;
    *output = REX_KERNEL_STATE()->user_profile()->xuid();
    return X_E_SUCCESS;
}
u32 XamUserGetSigninState_entry(u32 user) {
    return user == 0 ? 1 : 0;  // local, never signed into Xbox Live
}
i32 XamUserGetSigninInfo_entry(u32 user, u32 flags, mapped_void output) {
    if (!Writable(output.guest_address(), sizeof(SigninInfo))) return X_E_INVALIDARG;
    auto* info = output.as<SigninInfo*>();
    std::memset(info, 0, sizeof(*info));
    if (user >= 4 || flags) return X_E_INVALIDARG;
    if (user != 0) return X_E_NO_SUCH_USER;
    const auto* profile = REX_KERNEL_STATE()->user_profile();
    info->xuid = profile->xuid();
    info->state = 1;
    const auto name = profile->name();
    std::memcpy(info->name, name.data(), std::min(name.size(), sizeof(info->name) - 1));
    return X_E_SUCCESS;
}
u32 XamUserGetName_entry(u32 user, mapped_void output, u32 length) {
    if (user >= 4 || !length || !Writable(output.guest_address(), std::min(uint32_t(length), 16u))) return X_E_INVALIDARG;
    if (user != 0) return X_E_NO_SUCH_USER;
    const auto name = REX_KERNEL_STATE()->user_profile()->name();
    const size_t size = std::min<size_t>(length, 16);
    const size_t copied = std::min(name.size(), size - 1);
    auto* text = output.as<char*>();
    std::memcpy(text, name.data(), copied); text[copied] = '\0';
    return X_E_SUCCESS;
}
u32 XamUserCheckPrivilege_entry(u32 user, u32 privilege, mapped_u32 allowed) {
    if (!Writable(allowed.guest_address(), 4)) return X_ERROR_INVALID_PARAMETER;
    *allowed = 0;
    if (user != 0xFF && user >= 4) return X_ERROR_INVALID_PARAMETER;
    if (user != 0 && user != 0xFF) return X_ERROR_NO_SUCH_USER;
    return X_ERROR_SUCCESS;  // no Xbox online privileges on this local profile
}
u32 XamUserAreUsersFriends_entry(u32 user, u32 count, mapped_u64 xuids, mapped_u32 output, u32 overlapped) {
    if (output && !Writable(output.guest_address(), 4)) return X_ERROR_INVALID_PARAMETER;
    if (overlapped && !Writable(overlapped, sizeof(system::XAM_OVERLAPPED))) return X_ERROR_INVALID_PARAMETER;
    if ((!output && !overlapped) || (output && overlapped)) return X_ERROR_INVALID_PARAMETER;
    const uint32_t result = user >= 4 ? X_ERROR_INVALID_PARAMETER :
                            user ? X_ERROR_NO_SUCH_USER : X_ERROR_NOT_LOGGED_ON;
    if (output) { *output = 0; return result; }
    REX_KERNEL_STATE()->CompleteOverlappedImmediateEx(overlapped, X_ERROR_FUNCTION_FAILED,
                                                     X_HRESULT_FROM_WIN32(result), 0);
    return X_ERROR_IO_PENDING;
}
}

REX_EXPORT(__imp__XamUserGetXUID, rex::kernel::xam::XamUserGetXUID_entry)
REX_EXPORT(__imp__XamUserGetSigninState, rex::kernel::xam::XamUserGetSigninState_entry)
REX_EXPORT(__imp__XamUserGetSigninInfo, rex::kernel::xam::XamUserGetSigninInfo_entry)
REX_EXPORT(__imp__XamUserGetName, rex::kernel::xam::XamUserGetName_entry)
REX_EXPORT(__imp__XamUserCheckPrivilege, rex::kernel::xam::XamUserCheckPrivilege_entry)
REX_EXPORT(__imp__XamUserAreUsersFriends, rex::kernel::xam::XamUserAreUsersFriends_entry)
