#pragma once
#include <cstdint>
namespace ufc3::gpu::resolve {
// Evict only packed-color resolves whose EVERY write has a guest readback.
// One missing version permanently prevents retirement of that image.
struct Lifetime {
  uint64_t used_frame=0, mirrored_version=0, mirrored_work=0;
  void Readback(uint64_t version,uint64_t work) {
    if(version && version==mirrored_version+1) {
      mirrored_version=version;mirrored_work=work;
    }
  }
  bool Retirable(uint32_t format,uint64_t version,uint64_t frame,bool completed,bool pending) const {
    return format==15 && version && mirrored_version==version && mirrored_work && completed && !pending &&
      frame>used_frame && frame-used_frame>120;
  }
};
}
