#pragma once
#include <atomic>
#include <cstdint>
#include "overlay_state.inc"
namespace ufc3::gpu::guest_present {
// Original setter 82376BB8 writes device+13872; 8237B930 encodes it into
// the presentation command. 0 and 1 both select one cycle; IMMEDIATE maps
// to zero. Keep the game's requested interval to restore it when enabled.
inline constexpr uint32_t kIntervalOffset=13872,kImmediate=0x80000000u;
inline std::atomic<uint32_t> device{0},requested{1};
inline uint32_t Select(uint32_t original,bool sync){return sync?original:kImmediate;}
inline uint32_t Read(const uint8_t* p){uint32_t x;__builtin_memcpy(&x,p,4);return __builtin_bswap32(x);}
inline void Write(uint8_t* p,uint32_t x){x=__builtin_bswap32(x);__builtin_memcpy(p,&x,4);}
inline void Remember(uint32_t d,uint32_t interval){requested.store(interval);device.store(d,std::memory_order_release);}
inline bool Apply(uint8_t* base,uint32_t d,bool sync){
 if(!d||device.load(std::memory_order_acquire)!=d)return false;
 const uint32_t wanted=Select(requested.load(),sync);
 auto* slot=base+uint64_t(d)+kIntervalOffset;
 if(Read(slot)==wanted)return false;
 Write(slot,wanted);return true;
}
}
