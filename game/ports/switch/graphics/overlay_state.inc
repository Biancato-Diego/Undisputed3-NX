#pragma once
#include <atomic>
#include "video_config.inc"
#include "language_choice.inc"
#include "render_capture.inc"
#include "graphics_preferences.inc"
#include <cstdint>
namespace ufc3::gpu::overlay {
inline std::atomic<bool> visible{false},crowd{false},edge_aa{false},fxaa{true},bilinear{true},fsr{true};
inline std::atomic<int> queued_frames{2},selection{0},profile{0},texture_quality{1};
inline std::atomic<bool> show_fps{true},vsync{false};
inline std::atomic<int> output_frameskip{0};
inline std::atomic<int> fsr_diagnostic{0};
inline std::atomic<bool> auto_fps{true};
inline std::atomic<uint32_t> active_fps_target{60};
inline std::atomic<bool> settings_save_failed{false};
inline preferences::Values Settings(){return {uint32_t(profile.load()),uint32_t(crowd.load()),uint32_t(edge_aa.load()),uint32_t(fxaa.load()),uint32_t(bilinear.load()),uint32_t(fsr.load()),uint32_t(texture_quality.load()),uint32_t(queued_frames.load()),uint32_t(show_fps.load()),uint32_t(vsync.load()),uint32_t(output_frameskip.load()),uint32_t(fsr_diagnostic.load()),uint32_t(auto_fps.load())};}
inline bool LoadSettings(){
 preferences::Values v;if(!preferences::Load(v))return false;
 profile=v[0];crowd=bool(v[1]);edge_aa=bool(v[2]);fxaa=bool(v[3]);bilinear=bool(v[4]);fsr=bool(v[5]);texture_quality=v[6];queued_frames=v[7];show_fps=bool(v[8]);vsync=bool(v[9]);output_frameskip=v[10];fsr_diagnostic=v[11];auto_fps=bool(v[12]);return true;
}
inline bool SaveSettings(){const bool okay=preferences::Save(Settings());settings_save_failed=!okay;return okay;}
inline constexpr int kMenuRows=14,kVisibleRows=9;
inline int FirstVisibleRow(){const int row=selection.load();return row<kVisibleRows?0:row-kVisibleRows+1;}
inline bool SkipOutput(uint64_t frame){return output_frameskip.load()!=0 && !visible.load() && (frame&1)!=0;}
constexpr uint64_t kMinus=1ull<<11,kZL=1ull<<8,kZR=1ull<<9;
constexpr uint64_t kUp=1ull<<13,kDown=1ull<<15,kLeft=1ull<<12,kRight=1ull<<14,kA=1ull,kB=1ull<<1;
inline void Preset(int value){
 profile.store(value);texture_quality.store(value==2?0:1);crowd.store(value==2);edge_aa.store(value!=0);fxaa.store(value==0);
 queued_frames.store(value==0?2:1);bilinear.store(true);fsr.store(true);
}
struct Input {
 uint64_t previous=0,hold_start=0;bool holding=false,latched=false,drain=false,capture_latched=false;
 bool Poll(uint64_t buttons,uint64_t milliseconds) {
  const bool was_visible=visible.load();
  constexpr uint64_t kX=1ull<<2,kPlus=1ull<<10;
  const bool capture_chord=(buttons&(kX|kZL|kZR|kPlus))==(kX|kZL|kZR|kPlus);
  if(capture_chord&&!capture_latched){ufc3::gpu::capture::RequestManual();drain=true;}
  capture_latched=capture_chord;
  const bool chord=(buttons&(kMinus|kZL|kZR))==(kMinus|kZL|kZR);
  if(chord){
   if(!holding){holding=true;hold_start=milliseconds;}
   if(!latched&&milliseconds-hold_start>=1000){visible.store(!visible.load());latched=true;drain=true;}
  }else{holding=false;latched=false;}
  const uint64_t down=buttons&~previous;previous=buttons;
  bool block=visible.load()||drain||chord||capture_chord;
  if(visible.load()&&!chord){
   int row=selection.load();
   if(down&kUp)row=(row+kMenuRows-1)%kMenuRows;
   if(down&kDown)row=(row+1)%kMenuRows;
   selection.store(row);
   if(down&(kLeft|kRight|kA)){
    if(row==0){int value=profile.load();if(value>2)value=1;Preset((value+((down&kLeft)?2:1))%3);}
    else if(row==1){crowd.store(!crowd.load());profile.store(3);}
    else if(row==2){int mode=edge_aa.load()?2:fxaa.load()?1:0;mode=(mode+((down&kLeft)?2:1))%3;edge_aa.store(mode==2);fxaa.store(mode==1);profile.store(3);}
    else if(row==3){int mode=fsr.load()?2:bilinear.load()?1:0;mode=(mode+((down&kLeft)?2:1))%3;fsr.store(mode==2);bilinear.store(mode!=0);profile.store(3);}
    else if(row==4){texture_quality.store((texture_quality.load()+((down&kLeft)?2:1))%3);profile.store(3);}
    else if(row==5){video::Toggle();}
    else if(row==6){queued_frames.store(queued_frames.load()==1?2:1);profile.store(3);}
    else if(row==7){ufc3::language::Choose(ufc3::language::requested.load()==9?1:9);}
    else if(row==8)show_fps.store(!show_fps.load());
    else if(row==9)vsync.store(!vsync.load());
    else if(row==10)output_frameskip.store(output_frameskip.load()?0:1);
    else if(row==12){fsr_diagnostic.store((fsr_diagnostic.load()+((down&kLeft)?3:1))%4);}
    else if(row==13)auto_fps.store(!auto_fps.load());
    else {Preset(1);show_fps.store(true);vsync.store(false);output_frameskip.store(0);fsr_diagnostic.store(0);auto_fps.store(true);}
   }
   if(down&kB){visible.store(false);drain=true;}
  }
  if(drain&&!buttons&&!visible.load())drain=false;
  if(was_visible&&!visible.load())SaveSettings();
  return block;
 }
};
inline bool SkipEdges(uint32_t shader){return !edge_aa.load(std::memory_order_relaxed)&&(shader==43||shader==140||shader==367||shader==482);}
}
