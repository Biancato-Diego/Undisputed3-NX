// Horizon backend for the SDK filesystem. Positional IPC uses ordinary heap
// staging buffers so guest aliases are never passed to FS as IPC buffers.
#include <switch.h>
#include <rex/filesystem.h>
#include <rex/logging.h>
#include <rex/string/utf8.h>
#include <algorithm>
#include <array>
#include <cstdio>
#include <cstring>
#include <limits>
#include <mutex>
#include <new>
#include <sys/stat.h>
#include <unistd.h>

namespace {
std::filesystem::path executable_path = "sdmc:/switch/ufc3/ufc3-runtime.nro";
constexpr size_t kTransferSize = 256 * 1024;
bool Translate(const std::filesystem::path& path, FsFileSystem*& fs, char (&native)[FS_MAX_PATH]) {
    const auto text = path.string();
    if (text.find('\0') != std::string::npos) return false;
    return fsdevTranslatePath(text.c_str(), &fs, native) >= 0;
}
bool ValidRange(size_t offset, size_t length) {
    constexpr auto limit = static_cast<uint64_t>(INT64_MAX);
    return offset <= limit && length <= limit - offset;
}
uint64_t ToFileTime(time_t time) {
    constexpr int64_t epoch = 11644473600ll;
    const auto seconds = static_cast<int64_t>(time);
    if (seconds < -epoch || seconds > static_cast<int64_t>(UINT64_MAX / 10000000) - epoch) return 0;
    return static_cast<uint64_t>(seconds + epoch) * 10000000;
}
}
namespace ufc3::nx {
void SetExecutablePath(const char* path) {
    if (path && *path) executable_path = path;
}
}
namespace rex {
std::string path_to_utf8(const std::filesystem::path& path) { return path.string(); }
std::u16string path_to_utf16(const std::filesystem::path& path) { return string::to_utf16(path.string()); }
std::filesystem::path to_path(std::string_view path) { return std::string(path); }
std::filesystem::path to_path(std::u16string_view path) { return string::to_utf8(path); }

namespace filesystem {
static_assert(sizeof(off_t) >= 8, "SDK filesystem requires 64-bit offsets");
std::filesystem::path GetExecutablePath() { return executable_path; }
std::filesystem::path GetExecutableFolder() { return executable_path.parent_path(); }
std::filesystem::path GetUserFolder() { return "sdmc:/switch/ufc3"; }
FILE* OpenFile(const std::filesystem::path& path, std::string_view mode) {
    return std::fopen(path.c_str(), std::string(mode).c_str());
}
bool Seek(FILE* file, int64_t offset, int origin) { return file && fseeko(file, offset, origin) == 0; }
int64_t Tell(FILE* file) { return file ? ftello(file) : -1; }
bool TruncateStdioFile(FILE* file, uint64_t length) {
    if (!file || length > INT64_MAX || std::fflush(file)) return false;
    const auto position = Tell(file);
    if (position < 0 || ftruncate(fileno(file), static_cast<off_t>(length))) return false;
    return uint64_t(position) <= length || Seek(file, 0, SEEK_END);
}
bool CreateEmptyFile(const std::filesystem::path& path) {
    auto* file = OpenFile(path, "wb");
    return file && std::fclose(file) == 0;
}

class HorizonFileHandle;
static std::mutex native_files_mutex;
static std::vector<HorizonFileHandle*> native_files;
class HorizonFileHandle final : public FileHandle {
public:
    HorizonFileHandle(const std::filesystem::path& path, bool read, bool write)
        : FileHandle(path), readable_(read), writable_(write) {}
    ~HorizonFileHandle() override {
        std::lock_guard registry_lock(native_files_mutex);
        std::erase(native_files,this);
        if (directory_) fsDirClose(&dir_);
        else if (opened_) fsFileClose(&file_);
    }
    bool Open(FsFileSystem* fs, const char* path) {
        FsDirEntryType type;
        if (R_FAILED(fsFsGetEntryType(fs, path, &type))) return false;
        if (type == FsDirEntryType_Dir) {
            if (writable_) return false;
            directory_ = R_SUCCEEDED(fsFsOpenDirectory(fs, path,
                FsDirOpenMode_ReadDirs | FsDirOpenMode_ReadFiles, &dir_));
            return directory_;
        }
        // A query-only SDK handle still needs an OS handle. The readable_
        // flag continues to reject data reads when no read right was granted.
        const u32 mode = (readable_ || !writable_ ? FsOpenMode_Read : 0) |
            (writable_ ? FsOpenMode_Write | FsOpenMode_Append : 0);
        opened_ = R_SUCCEEDED(fsFsOpenFile(fs, path, mode, &file_));
        if(opened_){std::lock_guard registry_lock(native_files_mutex);native_files.push_back(this);}
        return opened_;
    }
    bool Read(size_t offset, void* buffer, size_t length, size_t* read) override {
        if (!read) return false;
        *read = 0;
        if (!opened_ || !readable_ || (!buffer && length) || !ValidRange(offset, length)) return false;
        std::lock_guard lock(mutex_);
        if (!length) return true;
        s64 file_size = 0;
        const auto size_rc = fsFileGetSize(&file_, &file_size);
        if (R_FAILED(size_rc) || file_size < 0) {
            REXFS_ERROR("Horizon file size '{}' failed: {:08X}", path_.string(), size_rc);
            return false;
        }
        // Horizon can reject an offset past EOF instead of returning zero
        // bytes. Normalize EOF here; a real IPC error still returns false.
        if (offset >= static_cast<u64>(file_size)) return true;
        length = std::min(length, static_cast<size_t>(file_size) - offset);
        if (length && !TransferBuffer()) return false;
        auto* destination = static_cast<uint8_t*>(buffer);
        while (*read < length) {
            const size_t chunk = std::min(length - *read, kTransferSize);
            u64 count = 0;
            const auto rc = fsFileRead(&file_, static_cast<s64>(offset + *read), transfer_.get(), chunk, FsReadOption_None, &count);
            if (R_FAILED(rc) || count > chunk) {
                REXFS_ERROR("Horizon read '{}' at {} failed: {:08X}", path_.string(), offset + *read, rc);
                return false;
            }
            std::memcpy(destination + *read, transfer_.get(), count);
            *read += count;
            if (count < chunk) break; // Successful short read at EOF.
        }
        return true;
    }
    bool Write(size_t offset, const void* buffer, size_t length, size_t* written) override {
        if (!written) return false;
        *written = 0;
        if (!opened_ || !writable_ || (!buffer && length) || !ValidRange(offset, length)) return false;
        std::lock_guard lock(mutex_);
        if (length && !TransferBuffer()) return false;
        const auto* source = static_cast<const uint8_t*>(buffer);
        while (*written < length) {
            const size_t chunk = std::min(length - *written, kTransferSize);
            std::memcpy(transfer_.get(), source + *written, chunk);
            const auto rc = fsFileWrite(&file_, static_cast<s64>(offset + *written), transfer_.get(), chunk, FsWriteOption_None);
            if (R_FAILED(rc)) {
                REXFS_ERROR("Horizon write '{}' at {} failed: {:08X}", path_.string(), offset + *written, rc);
                return false;
            }
            *written += chunk;
        }
        return true;
    }
    bool SetLength(size_t length) override {
        if (!opened_ || !writable_ || length > INT64_MAX) return false;
        std::lock_guard lock(mutex_);
        return R_SUCCEEDED(fsFileSetSize(&file_, static_cast<s64>(length)));
    }
    void Flush() override { FlushChecked(); }
    bool FlushChecked() {
        if (!opened_) return false;
        if (!writable_) return true;
        std::lock_guard lock(mutex_);
        const auto rc = fsFileFlush(&file_);
        if (R_FAILED(rc)) REXFS_ERROR("Horizon flush '{}' failed: {:08X}", path_.string(), rc);
        return R_SUCCEEDED(rc);
    }
    const std::filesystem::path& NativePath() const {return path_;}
private:
    bool TransferBuffer() {
        if (!transfer_) transfer_.reset(new(std::nothrow) uint8_t[kTransferSize]);
        return bool(transfer_);
    }
    FsFile file_{};
    FsDir dir_{};
    bool readable_, writable_, opened_ = false, directory_ = false;
    std::mutex mutex_;
    std::unique_ptr<uint8_t[]> transfer_;
};
std::unique_ptr<FileHandle> FileHandle::OpenExisting(const std::filesystem::path& path,
                                                  uint32_t access, bool /*allow_share_delete*/) {
    const bool read = access & (FileAccess::kGenericRead | FileAccess::kGenericAll | FileAccess::kFileReadData);
    const bool write = access & (FileAccess::kGenericWrite | FileAccess::kGenericAll | FileAccess::kFileWriteData | FileAccess::kFileAppendData);
    FsFileSystem* fs = nullptr;
    char native[FS_MAX_PATH];
    if (!Translate(path, fs, native)) return nullptr;
    auto result = std::make_unique<HorizonFileHandle>(path, read, write);
    return result->Open(fs, native) ? std::move(result) : nullptr;
}
bool GetInfo(const std::filesystem::path& path, FileInfo* result) {
    if (!result) return false;
    struct stat info{};
    if (stat(path.c_str(), &info) || (!S_ISDIR(info.st_mode) && !S_ISREG(info.st_mode)) || info.st_size < 0) return false;
    *result = {};
    result->type = S_ISDIR(info.st_mode) ? FileInfo::Type::kDirectory : FileInfo::Type::kFile;
    result->name = path.filename();
    result->path = path.parent_path();
    result->total_size = result->type == FileInfo::Type::kFile ? static_cast<size_t>(info.st_size) : 0;
    result->create_timestamp = ToFileTime(info.st_ctime);
    result->access_timestamp = ToFileTime(info.st_atime);
    result->write_timestamp = ToFileTime(info.st_mtime);
    return true;
}
std::vector<FileInfo> ListFiles(const std::filesystem::path& path) {
    FsFileSystem* fs = nullptr;
    char native[FS_MAX_PATH];
    if (!Translate(path, fs, native)) return {};
    FsDir dir;
    auto rc = fsFsOpenDirectory(fs, native, FsDirOpenMode_ReadDirs | FsDirOpenMode_ReadFiles, &dir);
    if (R_FAILED(rc)) return {};
    struct CloseDir { FsDir* dir; ~CloseDir() { fsDirClose(dir); } } close{&dir};
    std::vector<FsDirectoryEntry> entries(32);
    std::vector<FileInfo> result;
    while (true) {
        s64 count = 0;
        rc = fsDirRead(&dir, &count, entries.size(), entries.data());
        if (R_FAILED(rc) || count < 0 || static_cast<size_t>(count) > entries.size()) {
            REXFS_ERROR("Horizon directory enumeration '{}' failed: {:08X}", path.string(), rc);
            return {};
        }
        if (!count) break;
        for (s64 i = 0; i < count; ++i) {
            const auto& entry = entries[i];
            if (!std::memchr(entry.name, 0, sizeof(entry.name))) return {};
            if (!std::strcmp(entry.name, ".") || !std::strcmp(entry.name, "..")) continue;
            FileInfo info{};
            if (!GetInfo(path / entry.name, &info)) {
                REXFS_ERROR("Cannot stat enumerated entry '{}/{}'", path.string(), entry.name);
                return {};
            }
            result.push_back(std::move(info));
        }
    }
    return result;
}
} // namespace filesystem
} // namespace rex

namespace ufc3::nx {
bool FlushNativeStoragePath(const std::filesystem::path& path,bool subtree) {
    FsFileSystem* fs=nullptr;char native[FS_MAX_PATH];
    if(!Translate(path,fs,native))return false;
    FsDirEntryType type;
    if(R_FAILED(fsFsGetEntryType(fs,native,&type)))return false;
    const auto wanted=path.lexically_normal().generic_string();
    bool found=subtree;
    {
        // Keep handles alive while flushing, without reopening a file already
        // open for writing. Write uses only the per-file mutex, in this order.
        std::lock_guard registry_lock(rex::filesystem::native_files_mutex);
        for(auto* file:rex::filesystem::native_files){
            const auto value=file->NativePath().lexically_normal().generic_string();
            if(value!=wanted&&!(subtree&&value.starts_with(wanted+"/")))continue;
            found=true;if(!file->FlushChecked())return false;
        }
    }
    return found&&R_SUCCEEDED(fsFsCommit(fs));
}
}
