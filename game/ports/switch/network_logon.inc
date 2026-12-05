// Local metadata is available without Xbox Live authentication. The optional
// params of the TitleID query are not dereferenced (the title leaves r4 stale).
// References: Xenia netplay XNetLogonGetTitleID; Xenia canary xam_net.cc
// XNetLogonGetMachineID's explicit offline error 0x80151802.
namespace rex::kernel::xam {
u32 XNetLogonGetTitleID_entry(u32 caller, mapped_void params) {
    return REX_KERNEL_STATE()->title_id();
}
u32 XNetLogonGetMachineID_entry(mapped_u64 output) {
    if (!GuestRange(output.guest_address(), 8, true)) return X_E_INVALIDARG;
    *output = 0;
    return 0x80151802; // X_ERROR_LOGON_NOT_LOGGED_ON: no authenticated machine.
}
}
REX_EXPORT(__imp__XNetLogonGetTitleID, rex::kernel::xam::XNetLogonGetTitleID_entry)
REX_EXPORT(__imp__XNetLogonGetMachineID, rex::kernel::xam::XNetLogonGetMachineID_entry)
