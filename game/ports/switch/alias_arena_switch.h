#pragma once
#include <switch.h>
#include <cstddef>
#include <cstdint>
#include <vector>

namespace ufc3::nx {
// A sparse address reservation with heap-backed canonical pages and RW aliases.
// This is the native mapping primitive, not yet the full ReXGlue Memory backend.
class AliasArena {
public:
    static constexpr uint64_t kSize = 0x120001000ull;
    explicit AliasArena(size_t backing_budget = 512ull * 1024 * 1024) : backing_budget_(backing_budget) {}
    ~AliasArena();
    AliasArena(const AliasArena&) = delete;
    AliasArena& operator=(const AliasArena&) = delete;
    bool Initialize();
    bool PrepareMappings(size_t additional_blocks, size_t additional_views);
    bool Commit(uint64_t offset, size_t size);
    bool Alias(uint64_t destination, uint64_t source, size_t size);
    bool Shutdown();
    uint8_t* base() const { return base_; }
    Result last_result() const { return result_; }
    const char* stage() const { return stage_; }
    size_t committed_bytes() const { return committed_; }
    static constexpr bool ValidRange(uint64_t offset, uint64_t size) {
        return size && !(offset & 0xfff) && !(size & 0xfff) &&
               offset < kSize && size <= kSize - offset;
    }
private:
    struct Block { uint64_t offset; size_t size; void* backing; bool mapped; };
    struct View { uint64_t destination; uint64_t source; size_t size; };
    bool FreeRange(uint64_t offset, size_t size) const;
    bool Fail(const char* stage, Result result);
    uint8_t* base_ = nullptr;
    VirtmemReservation* reservation_ = nullptr;
    Handle process_ = INVALID_HANDLE;
    std::vector<Block> blocks_;
    std::vector<View> views_;
    size_t committed_ = 0;
    size_t backing_budget_;
    Result result_ = 0;
    const char* stage_ = "not initialized";
};

static_assert(AliasArena::ValidRange(0x100000000ull, 0x20000000));
static_assert(!AliasArena::ValidRange(0xfffffffffffff000ull, 0x2000));
static_assert(!AliasArena::ValidRange(1, 0x1000));
static_assert(!AliasArena::ValidRange(0, 0));
} // namespace ufc3::nx
