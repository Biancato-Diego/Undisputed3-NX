#include <rex/platform/env.h>
#include <cstdlib>
namespace rex::platform::env {
std::optional<std::string> get(std::string_view name) {
    const std::string key(name);
    if (const char* value = std::getenv(key.c_str())) return std::string(value);
    return std::nullopt;
}
bool set(std::string_view name, std::string_view value) {
    return setenv(std::string(name).c_str(), std::string(value).c_str(), 1) == 0;
}
bool unset(std::string_view name) { return unsetenv(std::string(name).c_str()) == 0; }
}
