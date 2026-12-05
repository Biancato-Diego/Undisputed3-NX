#pragma once
#include <filesystem>
namespace ufc3::nx {
// Resolve through the Horizon devoptab instead of POSIX absolute(), which
// treats a device-prefixed SD path as relative to the current directory.
std::filesystem::path AbsoluteHostPath(const std::filesystem::path& path);
}
