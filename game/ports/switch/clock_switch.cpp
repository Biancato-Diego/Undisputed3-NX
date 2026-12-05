// Native Horizon implementation of ReXGlue's host clock contract.
#include <switch.h>
#include <sys/time.h>
#include <cstdlib>
#include <rex/chrono/clock.h>

static_assert(REX_PLATFORM_SWITCH);

namespace rex::chrono {
uint64_t Clock::host_tick_frequency_platform() {
    // The ARM system counter is independent of the overclocked CPU frequency.
    return armGetSystemTickFreq();
}
uint64_t Clock::host_tick_count_platform() { return armGetSystemTick(); }
uint64_t Clock::QueryHostUptimeMillis() {
    const uint64_t ticks = armGetSystemTick(), hz = armGetSystemTickFreq();
    // Split the division to avoid overflowing ticks * 1000 on long uptimes.
    return (ticks / hz) * 1000 + (ticks % hz) * 1000 / hz;
}
uint64_t Clock::QueryHostSystemTime() {
    timeval now{};
    if (gettimeofday(&now, nullptr) != 0) std::abort();
    // Xbox/NT FILETIME: 100 ns units since 1601-01-01 UTC.
    constexpr uint64_t epoch_seconds = 11644473600ull;
    return (static_cast<uint64_t>(now.tv_sec) + epoch_seconds) * 10000000ull +
           static_cast<uint64_t>(now.tv_usec) * 10;
}
} // namespace rex::chrono
