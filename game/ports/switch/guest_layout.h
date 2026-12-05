#pragma once
#include <array>
#include <cstddef>
#include <cstdint>
#include <span>
#include <vector>

namespace ufc3::nx {
struct MemoryRange {
    uint64_t begin = 0;
    uint64_t end = 0;
    constexpr bool empty() const { return begin >= end; }
    constexpr uint64_t size() const { return empty() ? 0 : end - begin; }
};
struct GuestView {
    uint64_t guest;
    uint64_t size;
    uint64_t backing;
};
// ReXGlue 0.10.0 src/system/xmemory.cpp map_info, including the E-view offset.
inline constexpr std::array<GuestView, 9> kGuestViews{{
    {0x00000000ull, 0x40000000ull, 0x00000000ull},
    {0x40000000ull, 0x3F000000ull, 0x40000000ull},
    {0x7F000000ull, 0x01000000ull, 0x100000000ull},
    {0x80000000ull, 0x10000000ull, 0x80000000ull},
    {0x90000000ull, 0x10000000ull, 0x80000000ull},
    {0xA0000000ull, 0x20000000ull, 0x100000000ull},
    {0xC0000000ull, 0x20000000ull, 0x100000000ull},
    {0xE0000000ull, 0x20000000ull, 0x100001000ull},
    {0x100000000ull, 0x20000000ull, 0x100000000ull},
}};

constexpr MemoryRange ResolveGuestRange(uint64_t address, uint64_t size) {
    if (!size) return {};
    for (const auto& view : kGuestViews) {
        if (address < view.guest) continue;
        const uint64_t relative = address - view.guest;
        if (relative >= view.size || size > view.size - relative) continue;
        return {view.backing + relative, view.backing + relative + size};
    }
    return {};
}
constexpr MemoryRange Intersect(MemoryRange a, MemoryRange b) {
    MemoryRange result{a.begin > b.begin ? a.begin : b.begin, a.end < b.end ? a.end : b.end};
    return result.empty() ? MemoryRange{} : result;
}
// Existing ranges are sorted. Return the first uncommitted interval, allowing
// repeated/partially overlapping guest commits without replacing live pages.
constexpr MemoryRange NextCommitGap(MemoryRange request, std::span<const MemoryRange> existing) {
    uint64_t cursor = request.begin;
    for (const auto& range : existing) {
        if (range.end <= cursor) continue;
        if (range.begin > cursor)
            return {cursor, range.begin < request.end ? range.begin : request.end};
        if (range.end > cursor) cursor = range.end;
        if (cursor >= request.end) return {};
    }
    return cursor < request.end ? MemoryRange{cursor, request.end} : MemoryRange{};
}
struct CommitOperation {
    bool canonical;
    uint64_t destination;
    uint64_t source;
    uint64_t size;
};
// Plan the whole transaction before making any kernel calls. This can be
// evaluated at compile time, including partial/repeated commits and E aliases.
constexpr std::vector<CommitOperation> BuildCommitPlan(MemoryRange request,
                                                      std::span<const MemoryRange> existing) {
    std::vector<CommitOperation> operations;
    uint64_t cursor = request.begin;
    while (cursor < request.end) {
        const auto gap = NextCommitGap({cursor, request.end}, existing);
        if (gap.empty()) break;
        operations.push_back({true, gap.begin, gap.begin, gap.size()});
        for (const auto& view : kGuestViews) {
            const auto shared = Intersect(gap, {view.backing, view.backing + view.size});
            if (shared.empty()) continue;
            const auto destination = view.guest + shared.begin - view.backing;
            if (destination != shared.begin)
                operations.push_back({false, destination, shared.begin, shared.size()});
        }
        cursor = gap.end;
    }
    return operations;
}
} // namespace ufc3::nx
