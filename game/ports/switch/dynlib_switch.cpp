#include <rex/platform/dynlib.h>
#include <rex/logging.h>
#include <cstdlib>

namespace rex::platform {
DynamicLibrary::~DynamicLibrary() { Close(); }
DynamicLibrary::DynamicLibrary(DynamicLibrary&& other) noexcept : handle_(other.handle_) { other.handle_ = nullptr; }
DynamicLibrary& DynamicLibrary::operator=(DynamicLibrary&& other) noexcept {
    if (this != &other) { Close(); handle_ = other.handle_; other.handle_ = nullptr; }
    return *this;
}
bool DynamicLibrary::Load(const std::filesystem::path& path, SymbolResolution) {
    Close();
    REXLOG_ERROR("Desktop dynamic library loading is unavailable on Horizon: {}", path.string());
    return false;
}
void DynamicLibrary::Close() {
    // Load never manufactures a handle. A nonempty foreign handle cannot be
    // safely closed through either dlclose or FreeLibrary on Horizon.
    if (handle_) std::abort();
}
void* DynamicLibrary::GetRawSymbol(const char*) const { return nullptr; }
}
