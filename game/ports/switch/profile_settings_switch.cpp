#include <rex/hook.h>
#include <rex/kernel/xam/private.h>
#include <rex/system/kernel_state.h>
#include <rex/system/xam/user_profile.h>
#include <rex/system/xio.h>
#include <rex/types.h>
#include <array>
#include <cerrno>
#include <cstdio>
#include <cstring>
#include <mutex>
#include <string>
#include <sys/stat.h>
#include <vector>

namespace {
using namespace rex;
using namespace rex::system;
using rex::system::xam::UserProfile;
std::mutex settings_mutex;
thread_local bool probe_storage = false;
struct Record { uint8_t type = 0xFF; std::array<uint8_t, 8> scalar{}; std::vector<uint8_t> payload; };
bool Range(uint32_t address, uint32_t size, bool write) {
    if (!address || !size || uint64_t(address) + size > 0x100000000ull) return false;
    auto* memory = REX_KERNEL_MEMORY(); auto* heap = memory->LookupHeap(address);
    if (!heap || memory->LookupHeap(address + size - 1) != heap) return false;
    const auto required = write ? memory::PageAccess::kReadWrite : memory::PageAccess::kReadOnly;
    return (uint32_t(heap->QueryRangeAccess(address, address + size - 1)) & uint32_t(required)) == uint32_t(required);
}
bool TitleSpecific(uint32_t id) { return (id & 0x3F00) == 0x3F00; }
uint32_t Capacity(uint32_t id) { return (id >> 16) & 0xFFF; }
bool Variable(uint8_t type) { return type == 4 || type == 6; }
bool Known(uint8_t type) { return type == 1 || type == 2 || type == 3 || type == 4 || type == 5 || type == 6 || type == 7 || type == 0xFF; }
uint32_t Read32(const uint8_t* b) { return uint32_t(b[0]) << 24 | uint32_t(b[1]) << 16 | uint32_t(b[2]) << 8 | b[3]; }
void Put32(uint8_t* b, uint32_t value) { for (unsigned i = 0; i < 4; ++i) b[i] = uint8_t(value >> (24 - 8 * i)); }
uint32_t Checksum(const uint8_t* b, size_t size) { uint32_t value = 2166136261u; for (size_t i = 0; i < size; ++i) value = (value ^ b[i]) * 16777619u; return value; }
std::string Path(uint32_t title, uint32_t id) {
    const uint32_t scope = TitleSpecific(id) ? (title ? title : REX_KERNEL_STATE()->title_id()) : 0xFFFE07D1;
    char name[192];
    std::snprintf(name, sizeof(name), "sdmc:/switch/ufc3/%s/%08X-%016llX/%08X.pf",
                  probe_storage ? "profile-selftest" : "profile", scope,
                  static_cast<unsigned long long>(REX_KERNEL_STATE()->user_profile()->xuid()), id);
    return name;
}
uint32_t DecodeFile(const std::string& path, uint32_t id, Record& record) {
    FILE* file = std::fopen(path.c_str(), "rb");
    if (!file) return errno == ENOENT ? X_ERROR_FILE_NOT_FOUND : X_ERROR_FUNCTION_FAILED;
    std::array<uint8_t, 4129> bytes{};
    const size_t size = std::fread(bytes.data(), 1, bytes.size(), file);
    const bool error = std::ferror(file); std::fclose(file);
    if (error || size < 32 || size > 4128 || std::memcmp(bytes.data(), "U3PF", 4) || Read32(bytes.data() + 4) != 1 || Read32(bytes.data() + 8) != id) return X_ERROR_FUNCTION_FAILED;
    const uint32_t type = Read32(bytes.data() + 12), payload = Read32(bytes.data() + 16);
    if (type > 255 || !Known(uint8_t(type)) || payload > Capacity(id) || size != 32 + payload ||
        (!Variable(uint8_t(type)) && payload) ||
        (type != 0xFF && type != (id >> 28)) ||
        (type == 4 && (payload & 1)) || Read32(bytes.data() + 28 + payload) != Checksum(bytes.data(), 28 + payload)) return X_ERROR_FUNCTION_FAILED;
    record.type = uint8_t(type);
    std::memcpy(record.scalar.data(), bytes.data() + 20, 8);
    record.payload.assign(bytes.data() + 28, bytes.data() + 28 + payload);
    return X_ERROR_SUCCESS;
}
uint32_t Load(uint32_t title, uint32_t id, Record& record) {
    const auto path = Path(title, id);
    const auto result = DecodeFile(path, id, record);
    if (result == X_ERROR_SUCCESS) return result;
    const auto backup = DecodeFile(path + ".bak", id, record);
    if (backup == X_ERROR_SUCCESS) return backup;
    if (result != X_ERROR_FILE_NOT_FOUND || backup != X_ERROR_FILE_NOT_FOUND) return X_ERROR_FUNCTION_FAILED;
    if (TitleSpecific(id)) {
        if ((id >> 28) != 6) return X_ERROR_INVALID_PARAMETER;
        return X_ERROR_SUCCESS;  // unset title data is not fabricated
    }
    auto* setting = REX_KERNEL_STATE()->user_profile()->GetSetting(id);
    if (!setting || !setting->is_set) return X_ERROR_INVALID_PARAMETER;
    std::array<uint8_t, 4096> payload{};
    rex::system::xam::X_USER_PROFILE_SETTING_DATA data{};
    UserProfile::SettingByteStream stream(0, payload.data(), payload.size(), 0);
    setting->Append(&data, &stream);
    record.type = data.type;
    std::memcpy(record.scalar.data(), reinterpret_cast<uint8_t*>(&data) + 8, 8);
    if (Variable(record.type)) {
        const uint32_t size = data.binary.size;
        if (size > Capacity(id) || size > payload.size()) return X_ERROR_INVALID_PARAMETER;
        record.payload.assign(payload.begin(), payload.begin() + size);
    }
    return X_ERROR_SUCCESS;
}
uint32_t Save(uint32_t title, uint32_t id, const Record& record) {
    const auto path = Path(title, id);
    const auto root = std::string("sdmc:/switch/ufc3/") + (probe_storage ? "profile-selftest" : "profile");
    if ((mkdir(root.c_str(), 0777) && errno != EEXIST) ||
        (mkdir(path.substr(0, path.rfind('/')).c_str(), 0777) && errno != EEXIST)) return X_ERROR_FUNCTION_FAILED;
    std::vector<uint8_t> bytes(32 + record.payload.size());
    std::memcpy(bytes.data(), "U3PF", 4); Put32(bytes.data() + 4, 1); Put32(bytes.data() + 8, id);
    Put32(bytes.data() + 12, record.type); Put32(bytes.data() + 16, uint32_t(record.payload.size()));
    std::memcpy(bytes.data() + 20, record.scalar.data(), 8);
    if (!record.payload.empty()) std::memcpy(bytes.data() + 28, record.payload.data(), record.payload.size());
    Put32(bytes.data() + 28 + record.payload.size(), Checksum(bytes.data(), 28 + record.payload.size()));
    const auto temporary = path + ".tmp", backup = path + ".bak";
    FILE* file = std::fopen(temporary.c_str(), "wb");
    if (!file) return X_ERROR_FUNCTION_FAILED;
    bool ok = std::fwrite(bytes.data(), 1, bytes.size(), file) == bytes.size();
    if (std::fflush(file)) ok = false;
    if (std::fclose(file)) ok = false;
    if (!ok) return X_ERROR_FUNCTION_FAILED;
    if (std::remove(backup.c_str()) && errno != ENOENT) return X_ERROR_FUNCTION_FAILED;
    const bool had_old = std::rename(path.c_str(), backup.c_str()) == 0;
    if (!had_old && errno != ENOENT) return X_ERROR_FUNCTION_FAILED;
    if (std::rename(temporary.c_str(), path.c_str())) {
        if (had_old) std::rename(backup.c_str(), path.c_str());
        return X_ERROR_FUNCTION_FAILED;
    }
    Record verified;
    if (DecodeFile(path, id, verified) != X_ERROR_SUCCESS) return X_ERROR_FUNCTION_FAILED;
    std::remove(backup.c_str());
    return X_ERROR_SUCCESS;
}
uint32_t Finish(uint32_t result, uint32_t overlapped) {
    if (!overlapped) return result;
    REX_KERNEL_STATE()->CompleteOverlappedImmediate(overlapped, result);
    return X_ERROR_IO_PENDING;
}
}

namespace ufc3::nx {
void UseProfileProbeStorage(bool enabled) { probe_storage = enabled; }
}

namespace rex::kernel::xam {
u32 XamUserReadProfileSettings_entry(u32 title, u32 user, u32 xuid_count, mapped_u64 xuids,
    u32 count, mapped_u32 ids, mapped_u32 buffer_size, mapped_void buffer, mapped_void overlapped) {
    const uint32_t n = count, size_address = buffer_size.guest_address(), ov = overlapped.guest_address();
    if (!n || n > 32 || !Range(size_address, 4, true) || !Range(ids.guest_address(), n * 4, false) ||
        xuid_count > 1 || (ov && !Range(ov, sizeof(system::XAM_OVERLAPPED), true)) ||
        (!xuid_count && xuids)) return X_ERROR_INVALID_PARAMETER;
    if (xuid_count) {
        if (!Range(xuids.guest_address(), 8, false)) return X_ERROR_INVALID_PARAMETER;
        if (*xuids != REX_KERNEL_STATE()->user_profile()->xuid()) return Finish(X_ERROR_NO_SUCH_USER, ov);
    } else if (user != 0 && user != 0xFF) return Finish(user >= 4 ? X_ERROR_INVALID_PARAMETER : X_ERROR_NO_SUCH_USER, ov);
    const uint64_t requested_xuid = xuid_count ? uint64_t(*xuids) : 0;
    std::vector<uint32_t> requested_ids(n);
    for (uint32_t i = 0; i < n; ++i) requested_ids[i] = ids[i];
    std::vector<Record> records(n);
    uint32_t needed = 8 + n * sizeof(system::xam::X_USER_PROFILE_SETTING), result = X_ERROR_SUCCESS;
    {
        std::lock_guard lock(settings_mutex);
        for (uint32_t i = 0; i < n; ++i) {
            result = Load(title, requested_ids[i], records[i]);
            if (result) break;
            if (Variable(records[i].type)) needed += uint32_t(records[i].payload.size());
        }
    }
    if (result) return Finish(result, ov);
    const uint32_t supplied = *buffer_size;
    *buffer_size = needed;
    if (!buffer || supplied < needed) return X_ERROR_INSUFFICIENT_BUFFER;
    if (!Range(buffer.guest_address(), needed, true)) return X_ERROR_INVALID_PARAMETER;
    std::memset(buffer.as<void*>(), 0, needed);
    auto* header = buffer.as<be<uint32_t>*>();
    header[0] = n; header[1] = buffer.guest_address() + 8;
    auto* settings = reinterpret_cast<system::xam::X_USER_PROFILE_SETTING*>(buffer.as<uint8_t*>() + 8);
    uint32_t cursor = 8 + n * sizeof(*settings);
    for (uint32_t i = 0; i < n; ++i) {
        auto& out = settings[i]; const auto& record = records[i];
        out.from = record.type == 0xFF ? 0 : TitleSpecific(requested_ids[i]) ? 2 : 1;
        if (xuid_count) out.xuid = requested_xuid; else out.user_index = 0;
        out.setting_id = requested_ids[i]; out.data.type = record.type;
        if (Variable(record.type)) {
            out.data.binary.size = uint32_t(record.payload.size());
            out.data.binary.ptr = record.payload.empty() ? 0 : buffer.guest_address() + cursor;
            if (!record.payload.empty()) std::memcpy(buffer.as<uint8_t*>() + cursor, record.payload.data(), record.payload.size());
            cursor += uint32_t(record.payload.size());
        } else std::memcpy(out.data_bytes + 8, record.scalar.data(), 8);
    }
    return Finish(X_ERROR_SUCCESS, ov);
}

u32 XamUserWriteProfileSettings_entry(u32 title, u32 user, u32 count, mapped_void input, mapped_void overlapped) {
    const uint32_t n = count, ov = overlapped.guest_address();
    if (!n || n > 32 || !Range(input.guest_address(), n * sizeof(system::xam::X_USER_PROFILE_SETTING), false) ||
        (ov && !Range(ov, sizeof(system::XAM_OVERLAPPED), true))) return X_ERROR_INVALID_PARAMETER;
    if (user != 0) return Finish(user >= 4 ? X_ERROR_INVALID_PARAMETER : X_ERROR_NO_SUCH_USER, ov);
    auto* settings = input.as<const system::xam::X_USER_PROFILE_SETTING*>();
    std::vector<Record> records(n);
    std::vector<uint32_t> requested_ids(n);
    for (uint32_t i = 0; i < n; ++i) {
        auto& record = records[i]; const auto& setting = settings[i];
        record.type = setting.data.type;
        const uint32_t id = setting.setting_id;
        requested_ids[i] = id;
        // The upstream ABI accepts CONTENT (0) as a binary-write alias.
        // Persist the resulting setting as BINARY, as UserProfile does.
        if (record.type == 0 && (id >> 28) == 6) record.type = 6;
        if (!Known(record.type) || (record.type != 0xFF && record.type != (id >> 28))) return X_ERROR_INVALID_PARAMETER;
        if (record.type == 0xFF) continue;
        if (Variable(record.type)) {
            const uint32_t size = setting.data.binary.size, address = setting.data.binary.ptr;
            if (size > Capacity(id) || (record.type == 4 && (size & 1)) || (size && !Range(address, size, false))) return X_ERROR_INVALID_PARAMETER;
            if (size) { const auto* data = REX_KERNEL_MEMORY()->TranslateVirtual(address); record.payload.assign(data, data + size); }
        } else std::memcpy(record.scalar.data(), setting.data_bytes + 8, 8);
    }
    uint32_t result = X_ERROR_SUCCESS;
    {
        std::lock_guard lock(settings_mutex);
        for (uint32_t i = 0; i < n; ++i) {
            if (records[i].type == 0xFF) continue;
            result = Save(title, requested_ids[i], records[i]);
            if (result) break;
        }
    }
    return Finish(result, ov);
}
}
REX_EXPORT(__imp__XamUserReadProfileSettings, rex::kernel::xam::XamUserReadProfileSettings_entry)
REX_EXPORT(__imp__XamUserWriteProfileSettings, rex::kernel::xam::XamUserWriteProfileSettings_entry)
