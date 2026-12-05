#include <rex/filesystem.h>
#include <rex/filesystem/vfs.h>
#include <rex/filesystem/devices/host_path_device.h>
#include <rex/logging.h>
#include <array>
#include <cstring>

namespace ufc3::nx {
using rex::X_STATUS;
bool MountGameStorage(rex::filesystem::VirtualFileSystem& vfs) {
    constexpr const char* device = "\\Device\\Cdrom0";
    auto storage = std::make_unique<rex::filesystem::HostPathDevice>(
        device, "sdmc:/switch/ufc3/game", true);
    if (!storage->Initialize() || !vfs.RegisterDevice(std::move(storage))) return false;
    for (const char* link : {"game:", "d:", "dvd:"})
        if (!vfs.RegisterSymbolicLink(link, device)) return false;
    auto* canonical = vfs.ResolvePath("game:\\default.xex");
    auto* alternate = vfs.ResolvePath("D:\\DEFAULT.XEX");
    if (!canonical || canonical != alternate) return false;
    REXLOG_INFO("SDK game filesystem mounted read-only; aliases game:/d:/dvd: and case-insensitive XEX lookup: PASS");
    return true;
}

bool VerifyGameStorage(rex::filesystem::VirtualFileSystem& vfs) {
    using namespace rex::filesystem;
    File* opened = nullptr;
    FileAction action{};
    if (vfs.OpenFile(nullptr, "dvd:\\default.xex", FileDisposition::kOpen,
        FileAccess::kGenericRead, false, true, &opened, &action) != X_STATUS_SUCCESS || !opened) return false;
    auto destroy = [](File* file) { if (file) file->Destroy(); };
    std::unique_ptr<File, decltype(destroy)> file(opened, destroy);
    std::array<uint8_t, 8> first{}, tail{}, again{};
    size_t count = 0;
    if (file->ReadSync(first, 0, &count) != X_STATUS_SUCCESS || count != first.size() || std::memcmp(first.data(), "XEX2", 4)) return false;
    const auto size = file->entry()->size();
    if (size < first.size() || file->ReadSync(tail, size - tail.size(), &count) != X_STATUS_SUCCESS || count != tail.size()) return false;
    if (file->ReadSync(again, 0, &count) != X_STATUS_SUCCESS || count != first.size() || first != again) return false;
    if (file->ReadSync(again, size, &count) != X_STATUS_SUCCESS || count != 0) return false;
    // An empty write checks the access mask without modifying game data,
    // including if a future regression accidentally grants write access.
    size_t written = 0;
    if (!file->entry()->is_read_only() ||
        file->WriteSync({}, 0, &written) != X_STATUS_ACCESS_DENIED) return false;
    REXLOG_INFO("SDK VFS positional reads / EOF / read-only game data: PASS");
    return true;
}
}
