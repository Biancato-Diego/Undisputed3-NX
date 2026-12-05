#include <rex/runtime.h>
#include <rex/logging.h>
#include <rex/system/xam/user_profile.h>
#include <rex/system/xio.h>
#include <rex/system/xthread.h>
#include "kernel_imports_switch.h"
#include <array>
#include <cstring>

extern "C" {
void __imp__sub_823C3678(PPCContext&, uint8_t*);
void __imp__sub_823C36D0(PPCContext&, uint8_t*);
void __imp__sub_823CC690(PPCContext&, uint8_t*);
}
namespace ufc3::nx {
void UseProfileProbeStorage(bool enabled);

bool VerifyLocalProfileServices(PPCContext& ctx, uint8_t* base) {
    using namespace rex;
    using namespace rex::system;
    using namespace rex::system::xam;
    const PPCContext saved = ctx;
    auto* memory = Runtime::instance()->memory();
    const uint32_t scratch = memory->SystemHeapAlloc(0x2000);
    if (!scratch) return false;
    memory->Fill(scratch, 0x2000, 0xA5);
    auto* bytes = memory->TranslateVirtual(scratch);
    auto* xuid = memory->TranslateVirtual<be<uint64_t>*>(scratch + 8);
    const uint64_t expected = Runtime::instance()->kernel_state()->user_profile()->xuid();
    bool ok = expected != 0;
    for (const uint32_t user : {0u, 1u, 3u, 4u, 0xFFFFFFFFu}) {
        ctx.r3.u32 = user; ctx.r4.u32 = scratch + 8; ctx.lr = 0x82F5FC28;
        __imp__sub_823C3678(ctx, base);
        const uint32_t status = user == 0 ? 0 : user < 4 ? X_ERROR_NO_SUCH_USER : X_ERROR_INVALID_PARAMETER;
        ok = ctx.r3.u32 == status && uint64_t(*xuid) == (user == 0 ? expected : 0) &&
             ctx.lr == 0x82F5FC28 && ctx.r1.u64 == saved.r1.u64 && ctx.r13.u64 == saved.r13.u64 && ok;
    }
    for (const uint32_t mask : {1u, 2u, 3u, 4u, 7u, 0u, 5u, 8u}) {
        ctx.r3.u32 = 0; ctx.r4.u32 = mask; ctx.r5.u32 = scratch + 8;
        InvokeTitleImport("XamUserGetXUID", ctx, base);
        const bool valid = mask == 1 || mask == 2 || mask == 3 || mask == 4 || mask == 7;
        const uint32_t status = !valid ? X_E_INVALIDARG : (mask & 1) ? 0 : X_E_NO_SUCH_USER;
        ok = ctx.r3.u32 == status && uint64_t(*xuid) == ((valid && (mask & 1)) ? expected : 0) && ok;
    }
    for (const uint32_t user : {0u, 1u, 4u, 0xFFFFFFFFu}) {
        ctx.r3.u32 = user; InvokeTitleImport("XamUserGetSigninState", ctx, base);
        ok = ctx.r3.u32 == (user == 0 ? 1u : 0u) && ok;
    }
    ctx.r3.u32 = 0; ctx.r4.u32 = 0; ctx.r5.u32 = scratch + 32; ctx.lr = 0x82F5FC28;
    __imp__sub_823C36D0(ctx, base);
    ok = ctx.r3.u32 == 0 && *memory->TranslateVirtual<be<uint64_t>*>(scratch + 32) == expected &&
         *memory->TranslateVirtual<be<uint32_t>*>(scratch + 44) == 1 &&
         std::strcmp(reinterpret_cast<char*>(bytes + 56), "User") == 0 &&
         ctx.lr == 0x82F5FC28 && ctx.r1.u64 == saved.r1.u64 && ok;
    ctx.r3.u32 = 0; ctx.r4.u32 = scratch + 80; ctx.r5.u32 = 3;
    InvokeTitleImport("XamUserGetName", ctx, base);
    ok = ctx.r3.u32 == 0 && std::memcmp(bytes + 80, "Us\0", 3) == 0 && bytes[83] == 0xA5 && ok;
    ctx.r3.u32 = 0xFF; ctx.r4.u32 = 254; ctx.r5.u32 = scratch + 96;
    InvokeTitleImport("XamUserCheckPrivilege", ctx, base);
    ok = ctx.r3.u32 == 0 && *memory->TranslateVirtual<be<uint32_t>*>(scratch + 96) == 0 && ok;
    ctx.r3.u32 = 0; ctx.r4.u32 = 1; ctx.r5.u32 = scratch + 8; ctx.r6.u32 = scratch + 96; ctx.r7.u32 = 0;
    InvokeTitleImport("XamUserAreUsersFriends", ctx, base);
    ok = ctx.r3.u32 == X_ERROR_NOT_LOGGED_ON && *memory->TranslateVirtual<be<uint32_t>*>(scratch + 96) == 0 && ok;
    ctx.r3.u32 = 0; ctx.r4.u32 = 0; ctx.r5.u32 = scratch + 96;
    InvokeTitleImport("XamUserGetDeviceContext", ctx, base);
    ok = (ctx.r3.u32 == 0 || ctx.r3.u32 == X_E_DEVICE_NOT_CONNECTED) &&
         *memory->TranslateVirtual<be<uint32_t>*>(scratch + 96) == 0 && ok;
    for (unsigned i = 0; i < 8; ++i) ok = bytes[i] == 0xA5 && ok;
    for (unsigned i = 16; i < 32; ++i) ok = bytes[i] == 0xA5 && ok;
    for (unsigned i = 72; i < 80; ++i) ok = bytes[i] == 0xA5 && ok;
    REXLOG_INFO("Local profile identity / original XUID-signin wrappers / invalid slots / offline privileges / name canaries: {}", ok ? "PASS" : "FAIL");

    // Tests never write to the player's profile directory.
    UseProfileProbeStorage(true);
    auto* ids = memory->TranslateVirtual<be<uint32_t>*>(scratch + 0x200);
    const std::array<uint32_t, 4> requested{0x10040003, 0x63E83FFF, 0x402C0011, 0x20080030};
    auto* settings = memory->TranslateVirtual<X_USER_PROFILE_SETTING*>(scratch + 0x300);
    std::memset(settings, 0, 4 * sizeof(*settings));
    for (unsigned i = 0; i < 4; ++i) { ids[i] = requested[i]; settings[i].setting_id = requested[i]; settings[i].data.type = requested[i] >> 28; }
    settings[0].data.s32 = 0x12345678;
    const std::array<uint8_t, 6> blob{0, 0xFF, 0x38, 0x40, 0x81, 0};
    std::memcpy(bytes + 0x500, blob.data(), blob.size());
    settings[1].data.binary.size = blob.size(); settings[1].data.binary.ptr = scratch + 0x500;
    const std::array<uint8_t, 6> text{0, 'U', 0, 'F', 0, 0};
    std::memcpy(bytes + 0x520, text.data(), text.size());
    settings[2].data.unicode.size = text.size(); settings[2].data.unicode.ptr = scratch + 0x520;
    settings[3].data.s64 = 0x0102030405060708ull;
    ctx.r3.u32 = 0; ctx.r4.u32 = 4; ctx.r5.u32 = scratch + 0x300; ctx.r6.u32 = 0; ctx.lr = 0x82F5FC28;
    __imp__sub_823CC690(ctx, base);
    bool profile_ok = ctx.r3.u32 == 0 && ctx.r1.u64 == saved.r1.u64 && ctx.lr == 0x82F5FC28;
    // A second write exercises replacement of an existing file and the
    // CONTENT -> BINARY alias accepted by the original SDK.
    settings[1].data.type = 0;
    ctx.r3.u32 = 0; ctx.r4.u32 = 1; ctx.r5.u32 = scratch + 0x300 + sizeof(*settings); ctx.r6.u32 = 0; ctx.lr = 0x82F5FC28;
    __imp__sub_823CC690(ctx, base);
    profile_ok = ctx.r3.u32 == 0 && ctx.r1.u64 == saved.r1.u64 && ctx.lr == 0x82F5FC28 && profile_ok;
    settings[1].data.type = 6;
    auto* size = memory->TranslateVirtual<be<uint32_t>*>(scratch + 0x220);
    // The test worker starts at the top of its guest stack. A ninth HLE
    // argument belongs in a caller frame below that top, not at saved SP+84
    // in the unmapped guard page (the 0.40 preflight fault).
    constexpr uint32_t frame_size = 0x100;
    auto* pcr = memory->TranslateVirtual<X_KPCR*>(saved.r13.u32);
    const uint64_t frame_sp = saved.r1.u64 >= frame_size ? saved.r1.u64 - frame_size : 0;
    auto* frame_heap = frame_sp <= UINT32_MAX ? memory->LookupHeap(uint32_t(frame_sp)) : nullptr;
    const bool frame_valid = frame_sp && !(frame_sp & 15) &&
        frame_sp > uint32_t(pcr->stack_end_ptr) && saved.r1.u64 <= uint32_t(pcr->stack_base_ptr) &&
        frame_heap && memory->LookupHeap(saved.r1.u32 - 1) == frame_heap &&
        frame_heap->QueryRangeAccess(uint32_t(frame_sp), saved.r1.u32 - 1) == memory::PageAccess::kReadWrite;
    if (!frame_valid) {
        REXLOG_ERROR("Profile read caller frame is outside writable guest stack: SP={:08X}", saved.r1.u32);
        UseProfileProbeStorage(false); ctx = saved; memory->SystemHeapFree(scratch);
        return false;
    }
    auto* frame = memory->TranslateVirtual(uint32_t(frame_sp));
    std::array<uint8_t, frame_size> previous_frame{};
    std::memcpy(previous_frame.data(), frame, frame_size);
    *reinterpret_cast<be<uint32_t>*>(frame) = saved.r1.u32;
    ctx.r1.u64 = frame_sp;
    const uint32_t stack_argument = ctx.r1.u32 + 84;
    REXLOG_INFO("Validated PPC profile read caller frame: SP={:08X} arg9={:08X} stack={:08X}-{:08X}",
                ctx.r1.u32, stack_argument, uint32_t(pcr->stack_end_ptr), uint32_t(pcr->stack_base_ptr));
    auto read = [&](uint32_t output, uint32_t overlapped = 0) {
        if (ctx.r1.u64 != frame_sp) { profile_ok = false; return uint32_t(X_ERROR_INVALID_PARAMETER); }
        ctx.r3.u32 = 0; ctx.r4.u32 = 0xFF; ctx.r5.u32 = 0; ctx.r6.u32 = 0;
        ctx.r7.u32 = 4; ctx.r8.u32 = scratch + 0x200; ctx.r9.u32 = scratch + 0x220; ctx.r10.u32 = output;
        *memory->TranslateVirtual<be<uint32_t>*>(stack_argument) = overlapped;
        InvokeTitleImport("XamUserReadProfileSettings", ctx, base);
        return ctx.r3.u32;
    };
    *size = 0;
    profile_ok = read(0) == X_ERROR_INSUFFICIENT_BUFFER && *size == 180 && profile_ok;
    profile_ok = read(scratch + 0x800) == 0 && profile_ok;
    auto* header = memory->TranslateVirtual<be<uint32_t>*>(scratch + 0x800);
    auto* returned = memory->TranslateVirtual<X_USER_PROFILE_SETTING*>(scratch + 0x808);
    profile_ok = header[0] == 4 && header[1] == scratch + 0x808 &&
                 returned[0].data.s32 == 0x12345678 && returned[3].data.s64 == 0x0102030405060708ull &&
                 returned[1].data.binary.size == blob.size() && returned[2].data.unicode.size == text.size() &&
                 std::memcmp(memory->TranslateVirtual(returned[1].data.binary.ptr), blob.data(), blob.size()) == 0 &&
                 std::memcmp(memory->TranslateVirtual(returned[2].data.unicode.ptr), text.data(), text.size()) == 0 && profile_ok;
    for (unsigned i = 0; i < 4; ++i) profile_ok = returned[i].setting_id == requested[i] && profile_ok;
    for (unsigned i = 0x800 + 180; i < 0x800 + 196; ++i) profile_ok = bytes[i] == 0xA5 && profile_ok;

    // Complete a real overlapped read and observe its kernel event.
    ctx.r3.u32 = scratch + 0x600; ctx.r4.u32 = 0; ctx.r5.u32 = 1; ctx.r6.u32 = 0;
    InvokeTitleImport("NtCreateEvent", ctx, base);
    const uint32_t event = *memory->TranslateVirtual<be<uint32_t>*>(scratch + 0x600);
    if (ctx.r3.u32 == 0 && event) {
        auto* overlapped = memory->TranslateVirtual<XAM_OVERLAPPED*>(scratch + 0x620);
        *overlapped = {}; overlapped->event = event;
        profile_ok = read(scratch + 0x800, scratch + 0x620) == X_ERROR_IO_PENDING &&
                     overlapped->result == 0 && profile_ok;
        *memory->TranslateVirtual<be<uint64_t>*>(scratch + 0x650) = 0;
        ctx.r3.u32 = event; ctx.r4.u32 = 1; ctx.r5.u32 = 0; ctx.r6.u32 = scratch + 0x650;
        InvokeTitleImport("NtWaitForSingleObjectEx", ctx, base);
        profile_ok = ctx.r3.u32 == 0 && profile_ok;
        ctx.r3.u32 = event; InvokeTitleImport("NtClose", ctx, base);
    } else profile_ok = false;
    profile_ok = ctx.r1.u64 == frame_sp && ctx.r13.u64 == saved.r13.u64 &&
                 *reinterpret_cast<be<uint32_t>*>(frame) == saved.r1.u32 && profile_ok;
    std::memcpy(frame, previous_frame.data(), frame_size);
    UseProfileProbeStorage(false);
    ctx = saved;
    memory->SystemHeapFree(scratch);
    REXLOG_INFO("Profile settings / original write wrapper / SD reopen / scalar-binary-UTF16 / size query / stack ABI / overlapped event: {}", profile_ok ? "PASS" : "FAIL");
    return profile_ok && ok;
}
}
