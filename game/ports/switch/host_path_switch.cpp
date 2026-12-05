#include "host_path_switch.h"
#include <switch.h>
#include <cerrno>
#include <string>
#include <system_error>
#include <unistd.h>

namespace ufc3::nx {
std::filesystem::path AbsoluteHostPath(const std::filesystem::path& path) {
    const auto value = path.string();
    auto fail = [&]() -> std::filesystem::path {
        throw std::filesystem::filesystem_error("Cannot resolve Horizon device path", path,
            std::error_code(errno ? errno : EINVAL, std::generic_category()));
    };
    if (value.empty() || value.find('\0') != std::string::npos) { errno = EINVAL; return fail(); }
    char native[FS_MAX_PATH];
    FsFileSystem* fs = nullptr;
    if (fsdevTranslatePath(value.c_str(), &fs, native) < 0 || !fs || native[0] != '/') return fail();
    std::string device;
    const auto colon = value.find(':');
    if (colon != std::string::npos) device = value.substr(0, colon);
    else {
        char cwd[FS_MAX_PATH + 32];
        if (!getcwd(cwd, sizeof(cwd))) return fail();
        const std::string working(cwd);
        const auto separator = working.find(':');
        if (separator == std::string::npos) { errno = EINVAL; return fail(); }
        device = working.substr(0, separator);
    }
    // The filesystem pointer must correspond to the prefix we return.
    if (device.empty() || fsdevGetDeviceFileSystem(device.c_str()) != fs) { errno = EINVAL; return fail(); }
    return std::filesystem::path(device + ':' + native);
}
}
