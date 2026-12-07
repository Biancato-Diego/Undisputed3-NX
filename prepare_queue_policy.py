"""Local SDK adapter; retain queue fences, ordering and explicit flushes."""
from pathlib import Path
def source(s):
 s='#include "performance_controls.inc"\n'+s
 old='  qm.commandMemorySize = 1u << 20;\n  qm.flushThreshold = qm.commandMemorySize / 8;'
 assert s.count(old)==1
 return s.replace(old,'''  // No change to dependency barriers, checkpoint fences or frame queue depth.
  const bool large=ufc3::gpu::performance::large_queue.load();
  const auto policy=ufc3::gpu::performance::Policy(large);
  qm.commandMemorySize=policy.bytes;
  qm.flushThreshold=policy.threshold;
  ufc3::gpu::performance::queue_active=large;
  Registro("[queue-policy] memory=%u threshold=%u; original fences/flushes retained",policy.bytes,policy.threshold);''')
def write(root):
 sdk=root/'external/rex-deps/rexglue-sdk-nx-678f3ff20ef4229b2653410da7e8328973b2f081/src/ui/deko3d/nucleo.cpp'
 p=root/'game/ports/switch/graphics/nucleo.cpp';s=source(sdk.read_text())
 if not p.exists() or p.read_text()!=s:p.write_text(s)
