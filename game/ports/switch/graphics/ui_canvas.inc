#pragma once
#include <cstdint>
#include <cstring>
namespace ufc3::gpu::ui_canvas {
inline float Float(uint32_t word){float f;std::memcpy(&f,&word,4);return f;}
// Pixel-coordinate VS534/490 and packed VS443 share the title's 720p UI
// coordinate basis. Packed encoding alone does not make its caller resolution
// independent: the 0.140 console captures show text at 3/4 of its intended
// position when only pixel quads receive the correction.
// The540p screen query makes their incoming coordinates960x540. Correct only
// the main UI viewport; world-space sprites, atlases and3D stay untouched.
inline bool Correct(uint32_t vs,const uint32_t* constants,const float* viewport,float* ndc){
 if(viewport[0]!=0||viewport[1]!=0||viewport[2]!=960||viewport[3]!=540)return false;
 if(vs==534||vs==490){
  if(Float(constants[44])!=0||Float(constants[0])!=2.0f/1280||Float(constants[1])!=2.0f/720)return false;
 }else if(vs!=443)return false;
 const float sx=ndc[0],sy=ndc[1];
 ndc[0]=sx*(4.0f/3);ndc[1]=sy*(4.0f/3);
 ndc[2]+=sx/3;ndc[3]-=sy/3;
 return true;
}
// VS211 is shared by movies, legal screens and the presentation backdrop.
// Only the observed no-depth presentation composite is in540p pixel space.
inline bool CorrectBackground(uint32_t vs,uint32_t ps,uint32_t depth,bool depth_bound,
 const uint32_t* constants,const float* viewport,float* ndc){
 if(vs!=211||ps!=484||depth_bound||(depth&2))return false;
 if(viewport[0]!=0||viewport[1]!=0||viewport[2]!=960||viewport[3]!=540)return false;
 if(Float(constants[44])!=0||Float(constants[0])!=2.0f/1280||Float(constants[1])!=2.0f/720)return false;
 const float sx=ndc[0],sy=ndc[1];
 ndc[0]=sx*(4.0f/3);ndc[1]=sy*(4.0f/3);ndc[2]+=sx/3;ndc[3]-=sy/3;
 return true;
}
}
