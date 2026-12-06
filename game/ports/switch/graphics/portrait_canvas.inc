#pragma once
#include <cmath>
#include <cstdint>
#include <cstring>
namespace ufc3::gpu::portrait {
inline float Read(uint32_t value){float out;std::memcpy(&out,&value,4);return out;}
// The captured 540p split preview retains the original 720p portrait framing.
// Scope the fit to that camera and its body/depth shaders, never combat or UI.
inline bool Fit(uint32_t vs,bool depth_bound,const uint32_t* constants,const float* viewport,float* ndc){
 if(!depth_bound||viewport[0]!=0||viewport[1]!=0||viewport[2]!=960||viewport[3]!=540)return false;
 switch(vs){case 99:case 101:case 113:case 200:case 219:case 295:case 306:case 338:case 353:case 438:break;default:return false;}
 const float x=Read(constants[54*4+2]),y=Read(constants[55*4+2]);
 const float scale=Read(constants[54*4]),vertical=Read(constants[55*4+1]);
 if(!std::isfinite(x)||!std::isfinite(y)||!std::isfinite(scale)||!std::isfinite(vertical))return false;
 if(std::abs(std::abs(x)-.5f)>0.00001f||std::abs(y-(1.f/3))>0.00001f)return false;
 if(std::abs(scale-2.41421356f)>0.0001f||std::abs(vertical-scale*(16.f/9))>0.0001f)return false;
 if(std::abs(Read(constants[57*4+2])+1.f)>0.00001f)return false;
 const float distance=Read(constants[57*4+3]),offset=Read(constants[54*4+3]);
 if(!std::isfinite(distance)||!std::isfinite(offset)||distance<=0||std::abs(offset+x*distance)>.01f)return false;
 constexpr float fit=2.f/3;
 const float center=-x;
 ndc[0]*=fit;ndc[1]*=fit;
 ndc[2]=ndc[2]*fit+(1-fit)*center;
 ndc[3]=ndc[3]*fit+(1-fit)-48.f/540;
 return true;
}
}
