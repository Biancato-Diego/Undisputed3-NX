// Explicit read-only buffered mappings. Horizon has no host file-backed mmap;
// large data archives should use the positional FileHandle API instead.
#include <rex/memory/mapped_memory.h>
#include <rex/filesystem.h>
#include <rex/logging.h>
#include <vector>

namespace rex::memory {
namespace {
constexpr size_t kMappingLimit = 64 * 1024 * 1024;
class BufferedReadMapping final : public MappedMemory {
public:
    explicit BufferedReadMapping(std::unique_ptr<filesystem::FileHandle> file) : file_(std::move(file)) {}
    ~BufferedReadMapping() override { Close(); }
    bool Remap(size_t offset, size_t length) override {
        if (!file_) return false;
        filesystem::FileInfo info;
        if (!filesystem::GetInfo(file_->path(), &info) || info.type != filesystem::FileInfo::Type::kFile || offset > info.total_size) return false;
        if (!length) length = info.total_size - offset;
        if (!length || length > kMappingLimit || length > info.total_size - offset) return false;
        std::vector<uint8_t> bytes(length);
        size_t count = 0;
        if (!file_->Read(offset, bytes.data(), bytes.size(), &count) || count != length) return false;
        bytes_.swap(bytes);
        data_ = bytes_.data();
        size_ = bytes_.size();
        return true;
    }
    void Close(uint64_t truncate_size = 0) override {
        if (truncate_size) REXFS_ERROR("Cannot truncate a read-only buffered mapping");
        data_ = nullptr;
        size_ = 0;
        std::vector<uint8_t>().swap(bytes_);
        file_.reset();
    }
private:
    std::unique_ptr<filesystem::FileHandle> file_;
    std::vector<uint8_t> bytes_;
};
}
std::unique_ptr<MappedMemory> MappedMemory::Open(const std::filesystem::path& path, Mode mode, size_t offset, size_t length) {
    if (mode != Mode::kRead) {
        REXFS_ERROR("Read-write file mappings are not implemented on Horizon");
        return nullptr;
    }
    auto file = filesystem::FileHandle::OpenExisting(path, filesystem::FileAccess::kGenericRead);
    if (!file) return nullptr;
    auto mapping = std::make_unique<BufferedReadMapping>(std::move(file));
    if (!mapping->Remap(offset, length)) {
        REXFS_ERROR("Cannot create read-only buffered mapping '{}' (64 MiB maximum)", path.string());
        return nullptr;
    }
    return mapping;
}
}
