// Standalone image-data stage, following ReXGlue/Xenia's basic XEX block
// layout. Imports, TLS and title entrypoint execution belong to the kernel stage.
#include "xex_image_switch.h"
#include "xex_image_reference.h"
#include <rex/logging.h>
#include <rex/memory.h>
#include <rex/filesystem/vfs.h>
#include <rex/filesystem.h>
#include <array>
#include <cstdio>
#include <cstring>
#include <memory>
#include <vector>
#include "crypto/sha256.h"
#include "crypto/rijndael-alg-fst.h"

namespace ufc3::nx {
using rex::X_STATUS;
namespace {
uint32_t BE32(const uint8_t* p) {
    return (uint32_t(p[0]) << 24) | (uint32_t(p[1]) << 16) | (uint32_t(p[2]) << 8) | p[3];
}
uint16_t BE16(const uint8_t* p) { return (uint16_t(p[0]) << 8) | p[1]; }
uint32_t LE32(const uint8_t* p) {
    return uint32_t(p[0]) | (uint32_t(p[1]) << 8) | (uint32_t(p[2]) << 16) | (uint32_t(p[3]) << 24);
}
bool Fail(const char* reason) { REXLOG_ERROR("XEX image: {}", reason); return false; }
}
bool LoadOriginalXexImage(rex::memory::Memory& memory, rex::filesystem::VirtualFileSystem& filesystem,
                          const char* guest_path, LoadedImage& result) {
    result = {};
    rex::filesystem::File* opened = nullptr;
    rex::filesystem::FileAction action{};
    const auto status = filesystem.OpenFile(nullptr, guest_path,
        rex::filesystem::FileDisposition::kOpen, rex::filesystem::FileAccess::kGenericRead,
        false, true, &opened, &action);
    if (status != X_STATUS_SUCCESS || !opened) return Fail("cannot open default.xex through the SDK VFS");
    auto destroy = [](rex::filesystem::File* file) { if (file) file->Destroy(); };
    std::unique_ptr<rex::filesystem::File, decltype(destroy)> file(opened, destroy);
    const auto length = file->entry()->size();
    if (length < 24 || length > 64 * 1024 * 1024) return Fail("input length outside supported range");
    std::vector<uint8_t> input(static_cast<size_t>(length));
    size_t bytes_read = 0;
    if (file->ReadSync(input, 0, &bytes_read) != X_STATUS_SUCCESS || bytes_read != input.size())
        return Fail("short VFS read");
    REXLOG_INFO("Original XEX read through SDK VFS: path={} bytes={}", guest_path, bytes_read);
    file.reset();
    sha256::SHA256 sha;
    if (sha(input.data(), input.size()) != kExpectedXexSha256)
        return Fail("SHA256 differs from the XEX used to generate this port");
    if (std::memcmp(input.data(), "XEX2", 4)) return Fail("XEX2 signature missing");
    const uint32_t header_size = BE32(input.data() + 8), security = BE32(input.data() + 16);
    const uint32_t count = BE32(input.data() + 20);
    if (header_size >= input.size() || uint64_t(count) * 8 + 24 > header_size ||
        uint64_t(security) + 0x184 > header_size) return Fail("invalid XEX header extent");
    uint32_t format = 0, base = 0, entry = 0;
    for (uint32_t i = 0; i < count; ++i) {
        const uint8_t* option = input.data() + 24 + i * 8;
        const auto key = BE32(option), value = BE32(option + 4);
        if (key == 0x000003ff) format = value;
        if (key == 0x00010201) base = value;
        if (key == 0x00010100) entry = value;
    }
    const uint32_t image_size = BE32(input.data() + security + 4);
    if (base != kExpectedImageBase || entry != kExpectedImageEntry || image_size != kExpectedImageSize)
        return Fail("image layout differs from generated code");
    if (!format || uint64_t(format) + 8 > header_size) return Fail("file format info missing");
    const uint32_t format_size = BE32(input.data() + format);
    if (format_size < 8 || (format_size - 8) % 8 || uint64_t(format) + format_size > header_size)
        return Fail("invalid basic block table");
    const uint16_t encryption = BE16(input.data() + format + 4);
    const uint16_t compression = BE16(input.data() + format + 6);
    if (encryption != 1 || compression != 1) return Fail("unsupported encryption/compression for this game build");
    uint64_t data_total = 0, image_total = 0;
    const uint32_t blocks = (format_size - 8) / 8;
    for (uint32_t i = 0; i < blocks; ++i) {
        const auto* block = input.data() + format + 8 + i * 8;
        const auto bytes = BE32(block), zero = BE32(block + 4);
        if (bytes % 16) return Fail("encrypted block is not AES aligned");
        data_total += bytes;
        image_total += uint64_t(bytes) + zero;
        if (data_total > input.size() - header_size || image_total > image_size) return Fail("block outside image");
    }
    if (data_total != input.size() - header_size || ((image_total + 0xffff) & ~0xffffull) != image_size)
        return Fail("block totals differ from input/image alignment");
    auto* heap = memory.LookupHeap(base);
    if (!heap || !heap->AllocFixed(base, image_size, 65536,
            rex::memory::kMemoryAllocationReserve | rex::memory::kMemoryAllocationCommit,
            rex::memory::kMemoryProtectRead | rex::memory::kMemoryProtectWrite))
        return Fail("guest image allocation failed");
    auto* image = memory.TranslateVirtual(base);
    std::memset(image, 0, image_size);
    std::array<uint32_t, 4 * (MAXNR + 1)> schedule{};
    std::array<uint8_t, 16> session{}, iv{};
    int rounds = rijndaelKeySetupDec(schedule.data(), xe_xex2_retail_key, 128);
    rijndaelDecrypt(schedule.data(), rounds, input.data() + security + 0x150, session.data());
    rounds = rijndaelKeySetupDec(schedule.data(), session.data(), 128);
    size_t in = header_size, out = 0;
    for (uint32_t i = 0; i < blocks; ++i) {
        const auto* block = input.data() + format + 8 + i * 8;
        const auto bytes = BE32(block), zero = BE32(block + 4);
        for (uint32_t n = 0; n < bytes; n += 16) {
            rijndaelDecrypt(schedule.data(), rounds, input.data() + in + n, image + out + n);
            for (size_t j = 0; j < 16; ++j) image[out + n + j] ^= iv[j];
            std::memcpy(iv.data(), input.data() + in + n, iv.size());
        }
        in += bytes;
        out += size_t(bytes) + zero;
    }
    if (sha(image, image_size) != kExpectedImageSha256) return Fail("decoded image SHA256 mismatch");
    if (std::memcmp(image, "MZ", 2)) return Fail("decoded DOS header missing");
    const uint32_t pe = LE32(image + 0x3c);
    if (uint64_t(pe) + 24 > image_size || std::memcmp(image + pe, "PE\0\0", 4) ||
        uint16_t(image[pe + 4] | (image[pe + 5] << 8)) != 0x01f2)
        return Fail("decoded PowerPC PE header missing");
    result = {base, image_size, entry};
    REXLOG_INFO("Original XEX image loaded: base={:08X} size={} entry={:08X}; SHA256 verified", base, image_size, entry);
    return true;
}
} // namespace ufc3::nx
