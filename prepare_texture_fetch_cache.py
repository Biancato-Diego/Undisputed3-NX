"""Keep sampler dimensions in the per-fetch cache identity."""
from prepare_material_formats import once

def patch(text):
    text=once(text,'inline uint64_t ClaveFetch(const uint32_t* f) {',
              'inline uint64_t ClaveFetch(const uint32_t* f, uint16_t tipo_shader) {')
    text=once(text,'  return h ^ (h >> 32);\n}',
              '''  // PrepararTextura depends on tipo_shader (2D, stacked/3D, or cube),
  // even when all six guest fetch words are identical. An odd multiplier keeps
  // these types in distinct slots of the 512-entry cache for identical words.
  return h ^ (h >> 32) ^ (uint64_t(tipo_shader) * UINT64_C(0x9E3779B97F4A7C15));
}''')
    text=once(text,'cache_fetch_[ClaveFetch(fetch) & (cache_fetch_.size() - 1)]',
              'cache_fetch_[ClaveFetch(fetch, sampler.tipo) & (cache_fetch_.size() - 1)]')
    anchor='            // A 1x1 texture (Halo 3\'s fade and tint colors): its word as the guest wrote it.'
    return once(text,anchor,'''            if(ps->numero==532 || (texturas[sampler.registro]&0xFFFFF)<3)
              linea+=fmt::format("/type{}/decl{}/dim{}/raw={:08X},{:08X},{:08X},{:08X},{:08X},{:08X}",
                fetch[0]&3,sampler.tipo,(fetch[5]>>9)&3,fetch[0],fetch[1],fetch[2],fetch[3],fetch[4],fetch[5]);
'''+anchor)

def patch_textures(text):
    text=once(text,'#include <rex/cvar.h>', '#include <rex/cvar.h>\n#include "texture_fetch_policy.inc"')
    return once(text,'  if ((f[0] & 0x3) != uint32_t(xenos::FetchConstantType::kTexture)) {',
                '  if (!ufc3::gpu::texture::ReadableFetch(f[0])) {')
