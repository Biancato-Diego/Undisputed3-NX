// Console adapter status, distinct from the host's Wi-Fi or BSD service.
// This port supplies local BSD bootstrap/loopback, but no Xbox network
// adapter or Xbox Live transport. Keep the SDK's explicit "no link" result
// so the title can handle unavailability through its original offline path.
namespace rex::kernel::xam {
u32 NetDll_XNetGetEthernetLinkStatus_entry(u32 caller) {
  return 0;
}
}
REX_EXPORT(__imp__NetDll_XNetGetEthernetLinkStatus, rex::kernel::xam::NetDll_XNetGetEthernetLinkStatus_entry)
