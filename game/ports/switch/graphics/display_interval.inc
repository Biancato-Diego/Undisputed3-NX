#pragma once
namespace ufc3::gpu {
// Invoked on the display thread, after all three swapchain buffers exist.
// Cache only a successful call, so a rejected change is retried and not reported applied.
class DisplayInterval {
 public:
  void Reset(){applied_=-1;}
  template<class Apply> bool Update(bool enabled,Apply apply){
    const int wanted=enabled?1:0;
    if(wanted==applied_)return true;
    if(!apply(wanted))return false;
    applied_=wanted;return true;
  }
  int Applied()const{return applied_;}
 private:
  int applied_=-1;
};
}
