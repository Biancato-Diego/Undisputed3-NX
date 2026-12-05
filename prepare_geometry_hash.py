"""Use the streaming whole-range hash when phase sampling is disabled.

Never skip a byte or change guest progress invalidation / GPU block lifetimes.
The SDK's phase hashes remain available for its optional sampling path.
"""
from prepare_material_formats import once

def patch(t):
    t=once(t,'namespace rex::deko3d {','''#include "geometry_pmull.inc"
namespace ufc3::gpu::geometry {
// A named, non-inlined boundary lets native tests execute the linked routine.
__attribute__((noinline)) uint64_t FullHash(const uint8_t* data, uint32_t bytes) {
  // Keep the short-range XXH3 path. PMULL checks every byte of larger ranges.
  if(bytes>=512)return banjo::pmull_fingerprint::Fingerprint(data,bytes,0x554643332d4e5800ull);
  return XXH3_64bits(data, bytes);
}
}
namespace rex::deko3d {''')
    t=once(t,'  const uint64_t huella = Huellas(datos, bytes, fases);','''  // With sampling off, eight phase fingerprints are never consumed. Hash the
  // entire live source once using XXH3's bulk loop instead of a hash per 64B.
  const uint64_t huella = muestreo_ ? Huellas(datos, bytes, fases)
                                   : ufc3::gpu::geometry::FullHash(datos, bytes);''')
    t=once(t,'  const bool con_fases = (bytes + kLinea - 1) / kLinea > kFases;',
               '  const bool con_fases = muestreo_ && (bytes + kLinea - 1) / kLinea > kFases;')
    # New entries and changed ranges copy this array even without phases.
    t=t.replace('uint64_t fases[kFases];','uint64_t fases[kFases]{};')
    return t
