#include "guest_layout.h"
namespace {
using namespace ufc3::nx;
static_assert(ResolveGuestRange(0xA0001234, 4).begin == 0x100001234ull);
static_assert(ResolveGuestRange(0xC0001234, 4).begin == 0x100001234ull);
static_assert(ResolveGuestRange(0xE0000234, 4).begin == 0x100001234ull);
static_assert(ResolveGuestRange(0x7F001234, 4).begin == 0x100001234ull);
static_assert(ResolveGuestRange(0x80001234, 4).begin == 0x80001234ull);
static_assert(ResolveGuestRange(0x90001234, 4).begin == 0x80001234ull);
static_assert(ResolveGuestRange(0xFFFFFFFF, 1).end == 0x120001000ull);
static_assert(ResolveGuestRange(0xFFFFFFFF, 2).empty());
static_assert(ResolveGuestRange(0x7EFFF000, 0x2000).empty());
static_assert(ResolveGuestRange(0x8FFFF000, 0x2000).empty());
static_assert(ResolveGuestRange(0x120000000, 1).empty());
static_assert(ResolveGuestRange(0xFFFFFFFFFFFFFFF0ull, 0x1000).empty());
static_assert(ResolveGuestRange(0, 0).empty());
constexpr std::array<MemoryRange, 3> ranges{{{0x1000, 0x3000}, {0x4000, 0x6000}, {0x7000, 0x8000}}};
static_assert(NextCommitGap({0, 0x9000}, ranges).end == 0x1000);
static_assert(NextCommitGap({0x1000, 0x9000}, ranges).begin == 0x3000);
static_assert(NextCommitGap({0x1000, 0x9000}, ranges).end == 0x4000);
static_assert(NextCommitGap({0x4000, 0x5000}, ranges).empty());
static_assert(NextCommitGap({0x2000, 0x7000}, ranges).begin == 0x3000);
static_assert(NextCommitGap({0x7000, 0x9000}, ranges).begin == 0x8000);
static_assert(Intersect({0x1000, 0x3000}, {0x2000, 0x4000}).size() == 0x1000);
static_assert(Intersect({0x1000, 0x2000}, {0x2000, 0x3000}).empty());
static_assert([] {
    const auto plan = BuildCommitPlan({0x100000000ull, 0x100010000ull}, {});
    return plan.size() == 5 && plan[0].canonical &&
        plan[1].destination == 0x7F000000 && plan[2].destination == 0xA0000000 &&
        plan[3].destination == 0xC0000000 && plan[4].destination == 0xE0000000 &&
        plan[4].source == 0x100001000ull && plan[4].size == 0xF000;
}());
static_assert([] {
    const auto plan = BuildCommitPlan({0x80000000, 0x80010000}, {});
    return plan.size() == 2 && plan[0].canonical && plan[1].destination == 0x90000000;
}());
static_assert([] {
    constexpr std::array<MemoryRange, 1> used{{{0x80000000, 0x80010000}}};
    return BuildCommitPlan(ResolveGuestRange(0x90008000, 0x1000), used).empty();
}());
static_assert([] {
    constexpr std::array<MemoryRange, 1> used{{{0x100000000ull, 0x100010000ull}}};
    const auto plan = BuildCommitPlan({0x10000F000ull, 0x100020000ull}, used);
    return plan.size() == 5 && plan[0].source == 0x100010000ull &&
        plan[0].size == 0x10000 && plan[4].destination == 0xE000F000 && plan[4].size == 0x10000;
}());
static_assert([] {
    const auto plan = BuildCommitPlan({0x101000000ull, 0x101001000ull}, {});
    return plan.size() == 4 && plan[1].destination == 0xA1000000 &&
        plan[2].destination == 0xC1000000 && plan[3].destination == 0xE0FFF000;
}());
static_assert([] {
    const auto plan = BuildCommitPlan(ResolveGuestRange(0xFFFFF000, 0x1000), {});
    return plan.size() == 2 && plan[0].source == 0x120000000ull &&
        plan[1].destination == 0xFFFFF000 && plan[1].size == 0x1000;
}());
}
