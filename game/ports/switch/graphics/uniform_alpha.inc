#pragma once
#include <cmath>
#include <cstdint>
#include <cstring>
#include "uniform_alpha_programs.inc"
namespace ufc3::gpu::uniform_alpha {
// Match the translator's ordered IEEE comparisons, including NaNs and signed
// zero. Never change a failing comparison, even if its geometry is invisible.
inline bool Pass(uint32_t op,float a,float b){
 switch(op&7u){case 0:return false;case 1:return a<b;case 2:return a==b;
 case 3:return a<=b;case 4:return a>b;case 5:return a!=b;case 6:return a>=b;default:return true;}
}
inline bool Elide(uint32_t id,uint64_t hash,uint32_t kills,uint32_t outputs,
                  const uint32_t* constants,uint32_t op,float reference){
 if(kills!=1 || (outputs&0x10u) || !constants)return false;
 const auto* material=Find(id,hash);if(!material)return false;
 float alpha;std::memcpy(&alpha,constants+material->word,sizeof(alpha));
 // Falling back on exceptional operands also avoids CPU/GPU denormal-mode
 // differences. Alpha zero (including -0) is representable exactly on both.
 if(!std::isfinite(alpha)||!std::isfinite(reference) ||
    std::fpclassify(alpha)==FP_SUBNORMAL || std::fpclassify(reference)==FP_SUBNORMAL)return false;
 return Pass(op,alpha,reference);
}
}
