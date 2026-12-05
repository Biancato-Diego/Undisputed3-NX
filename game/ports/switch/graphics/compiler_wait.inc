#pragma once
namespace ufc3::gpu::compiler_wait {
inline constexpr unsigned kPollSeconds=5;
inline constexpr unsigned kMaxPolls=24;
inline bool Expired(unsigned completed_polls) {return completed_polls>=kMaxPolls;}
}
