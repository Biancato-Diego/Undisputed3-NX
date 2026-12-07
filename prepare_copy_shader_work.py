"""Reduce host preparation work; retain all copies, fences and shader matching."""
from prepare_material_formats import once

def header(s):
 s=once(s,'#include "resolve_lifetime.inc"','#include "resolve_lifetime.inc"\n#include "resolve_band_index.inc"')
 return once(s,'  std::unordered_map<uint32_t, Resuelta> resueltas_;',
  '  std::unordered_map<uint32_t, Resuelta> resueltas_;\n  ufc3::gpu::resolve::BandIndex<Resuelta> band_index_;')

def destinos(s):
 start=s.index('RenderDk::Resuelta* RenderDk::BandaDe(')
 end=s.index('\nRenderDk::Resuelta* RenderDk::ObtenerResuelta',start)
 body=s[start:end]
 body=once(body,'  for (auto& [b, r] : resueltas_) {',
 '''  const bool indexed=band_index_.Prepare(resueltas_);
  auto match=[&](uint32_t b,Resuelta& r)->Resuelta* {''')
 body=once(body,'      continue;', '      return nullptr;')
 body=once(body,'  }\n  return nullptr;', '''    return nullptr;
  };
  if(indexed) {
    for(const auto& [b,r]:band_index_.Candidates(ancho,profundidad))
      if(auto* result=match(b,*r))return result;
  } else {
    // Bound index memory. Oversized tables retain the original full scan.
    for(auto& [b,r]:resueltas_)if(auto* result=match(b,r))return result;
  }
  return nullptr;''')
 s=s[:start]+body+s[end:]
 # Invalidate before erase/emplace, including erase+insert at identical size.
 s=once(s,'    resueltas_.erase(it);','    band_index_.Invalidate();\n    resueltas_.erase(it);')
 s=once(s,'  return &resueltas_.emplace(base, std::move(r)).first->second;',
  '  band_index_.Invalidate();\n  return &resueltas_.emplace(base, std::move(r)).first->second;')
 s=once(s,'        it=cache.erase(it);bytes-=size;saved+=size;++retired;',
  '        band_index_.Invalidate();\n        it=cache.erase(it);bytes-=size;saved+=size;++retired;')
 return s

def gpu(s):
 # The PM4 scratch buffer has no consumers after ShaderLoaded returns. Transfer
 # its allocation to the bound stage rather than copying the words a second time.
 # Exact full-code comparison, identification, bootstrap and generation stay put.
 s=once(s,'      ps_microcode_ = microcode_;','      ps_microcode_.swap(microcode_);')
 return once(s,'    vs_microcode_ = microcode_;  // patched by D3D: the vertex input is read from here',
  '    vs_microcode_.swap(microcode_);  // ownership transfer; exact D3D-patched fetch words retained')
