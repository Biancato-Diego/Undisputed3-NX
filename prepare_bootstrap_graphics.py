"""Integrate the validated exact-match XEX bootstrap library into the adapter."""
from pathlib import Path
import json
ROOT=Path(__file__).resolve().parent

def write_bootstrap_fixture():
    report=json.loads((ROOT/'reports/graphics-bootstrap-shaders.json').read_text())
    assert report['result']=='PASS' and report['entries']==6
    out='''#pragma once
#include <array>
#include <cstddef>
#include <cstdint>
#include <span>
namespace ufc3::shaders::bootstrap {
'''
    for i,row in enumerate(report['shaders']):
        out+=f'inline constexpr std::array<uint32_t, {len(row["words"])}> kCode{i}'+'{'+','.join(hex(w) for w in row['words'])+'};\n'
    out+='struct Program { bool vertex; std::span<const uint32_t> words; };\n'
    out+='inline constexpr std::array<Program, 6> kPrograms{{'+','.join('{'+str(row['stage']==0).lower()+f', kCode{i}'+'}' for i,row in enumerate(report['shaders']))+'}};\n'
    out+='''inline constexpr uint32_t Find(bool vertex, std::span<const uint32_t> words) {
  for (uint32_t i=0; i<kPrograms.size(); ++i) {
    const auto& program=kPrograms[i];
    if (vertex!=program.vertex || words.size()!=program.words.size()) continue;
    bool equal=true;
    for (size_t w=0; w<words.size(); ++w) if (words[w]!=program.words[w]) { equal=false; break; }
    if (equal) return i;
  }
  return uint32_t(kPrograms.size());
}
}
'''
    p=ROOT/'game/ports/switch/graphics/bootstrap_packets.inc'
    if not p.exists() or p.read_text(encoding='utf-8')!=out:p.write_text(out,encoding='utf-8')

def patch_shader_library(text):
    text=text.replace('#include "ds_shader_library.h"','#include "ds_shader_library.h"\n#include "bootstrap_packets.inc"',1)
    text=text.replace('e.microcodigo[size_t(elemento.instruccion) * 3 + j] &= kFetchConserva[j];',
        'if (c.U32(12) != 0x55464333) e.microcodigo[size_t(elemento.instruccion) * 3 + j] &= kFetchConserva[j];',1)
    text=text.replace('  ds::BibliotecaShaders biblioteca;', '  ds::BibliotecaShaders biblioteca;\n  ds::BibliotecaShaders bootstrap_library;\n  std::array<const EntradaShader*, 6> bootstrap_entries{};',1)
    anchor='  const auto& shaders = d.biblioteca.shaders();'
    assert text.count(anchor)==1
    text=text.replace(anchor,'''  try { d.bootstrap_library.Cargar(archivo.parent_path() / "ufc3_bootstrap_shaders.dslib"); }
  catch (const std::exception& e) {
    REXLOG_ERROR("[shaders] bootstrap library failed: {}", e.what()); return false;
  }
  const auto& bootstrap_shaders=d.bootstrap_library.shaders();
  if (bootstrap_shaders.size()!=6) return false;
''' + anchor)
    text=text.replace('  d.entradas.reserve(shaders.size());','  d.entradas.reserve(shaders.size()+bootstrap_shaders.size());')
    text=text.replace('  d.entradas.clear();','  d.entradas.clear();\n  d.bootstrap_entries.fill(nullptr);')
    anchor='  for (uint32_t i = 0; i < d.entradas.size(); ++i) {'
    assert text.count(anchor)==1
    text=text.replace(anchor,'''  for (uint32_t i=0; i<bootstrap_shaders.size(); ++i) {
    const auto& shader=bootstrap_shaders[i];
    const Contenedor container{shader.original};
    if (!container.Hay(0,36) || container.U32(12)!=0x55464333) return false;
    EntradaShader e; e.juego=&shader; e.spirv=shader.spirv; e.huella_contenedor=shader.huella;
    e.numero=uint32_t(shaders.size()+i);
    if (Leer(shader,e)) return false;
    const auto id=bootstrap::Find(e.vertices,e.microcodigo);
    if (id>=6 || d.bootstrap_entries[id]) return false;
    TiposDesdeSpirv(e.spirv,e.samplers);
    if (!e.vertices) { e.kills=ContarKills(e.spirv); e.descarta=e.kills!=1; }
    d.entradas.push_back(std::move(e));
    d.bootstrap_entries[id]=&d.entradas.back();
  }
  REXLOG_INFO("[shaders] exact XEX bootstrap library: 6 entries (5 VS, 1 PS), unchanged instruction words");
''' + anchor)
    anchor='  const uint64_t huella = Huella(vertices, microcodigo);'
    assert text.count(anchor)==1
    text=text.replace(anchor,'''  const auto bootstrap_id=bootstrap::Find(vertices,microcodigo);
  if (bootstrap_id<d.bootstrap_entries.size()) {
    const auto* entry=d.bootstrap_entries[bootstrap_id];
    REXLOG_DEBUG("[shaders] exact XEX bootstrap {} matched n{}", vertices ? "VS" : "PS", entry->numero);
    return entry;
  }
''' + anchor)
    # Generated wrappers require exact microcode equality; never enter the base
    # library's fetch masking or similarity heuristics for these programs.
    text=text.replace('    d.candidatos[{e.vertices, uint32_t(e.microcodigo.size())}].push_back(i);',
        '    if (Contenedor{static_cast<const ds::Shader*>(e.juego)->original}.U32(12)!=0x55464333)\n      d.candidatos[{e.vertices, uint32_t(e.microcodigo.size())}].push_back(i);',1)
    text=text.replace('#include <exception>','#include <exception>\n#include <fstream>',1)
    anchor='''    if (!elegido && d.avisos_cargas++ < kMaxAvisos) {'''
    assert text.count(anchor)==1
    text=text.replace(anchor,'''    if (!elegido && d.avisos_cargas < 8 && !microcodigo.empty() && microcodigo.size()<=16384) {
      std::error_code error;
      const std::filesystem::path directory="sdmc:/switch/ufc3/shader-captures";
      std::filesystem::create_directories(directory,error);
      if (!error) {
        const auto name=fmt::format("{}_{:016X}.bin",vertices ? "vs" : "ps",huella);
        std::ofstream capture(directory/name,std::ios::binary|std::ios::trunc);
        for (auto word:microcodigo) {
          const char bytes[]{char(word>>24),char(word>>16),char(word>>8),char(word)};
          capture.write(bytes,4);
        }
        capture.close();
        if (capture) REXLOG_INFO("[shaders] captured exact unknown microcode: {} ({} words)",name,microcodigo.size());
      }
    }
''' + anchor)
    return text

def patch_bootstrap_gpu(text):
    text=text.replace('#include "me_init_packet.inc"','#include "me_init_packet.inc"\n#include "bootstrap_packets.inc"',1)
    start=text.index('    words[19] = xenos::MakePacketType3(xenos::PM4_MEM_WRITE, 2);')
    end=text.index('    words[128] = 0;',start)
    text=text[:start]+'''    uint32_t end=19;
    for (uint32_t id=0;id<ufc3::shaders::bootstrap::kPrograms.size();++id) {
      const auto& shader=ufc3::shaders::bootstrap::kPrograms[id];
      words[end++]=xenos::MakePacketType3(xenos::PM4_IM_LOAD_IMMEDIATE,uint32_t(shader.words.size()+2));
      words[end++]=shader.vertex ? 0 : 1;
      words[end++]=uint32_t(shader.words.size());
      for (auto word:shader.words) words[end++]=word;
    }
    words[end++]=xenos::MakePacketType3(xenos::PM4_MEM_WRITE,2);
    words[end++]=(physical+512)|2;
    words[end++]=0x13579BDF;
''' + text[end:]
    text=text.replace('InitializeRingBuffer(physical, 4);  // 32 words','InitializeRingBuffer(physical, 7);  // 256 words; all six programs; sequence uses 151')
    text=text.replace('kRegCpRbWptr * 4, 22)', 'kRegCpRbWptr * 4, end)')
    text=text.replace('readback != 22','readback != end').replace('uint32_t(words[129]) != 22','uint32_t(words[129]) != end')
    text=text.replace('uint32_t(words[129]) == 22 && me_init_seen_', 'uint32_t(words[129]) == end && bootstrap_stage_bits_.load(std::memory_order_acquire)==63 && me_init_seen_')
    text=text.replace('checked ME_INIT / PM4 MEM_WRITE', 'checked ME_INIT / exact XEX/captured VS-PS (6 programs) / PM4 MEM_WRITE')
    text=text.replace('    me_init_seen_.store(false, std::memory_order_release);', '    me_init_seen_.store(false, std::memory_order_release);\n    bootstrap_stage_bits_.store(0, std::memory_order_release);')
    text=text.replace('  std::atomic<bool> me_init_seen_{false};','  std::atomic<bool> me_init_seen_{false};\n  std::atomic<uint32_t> bootstrap_stage_bits_{0};')
    anchor='''        read = 0;  // InitializeRingBuffer leaves the read pointer at zero'''
    assert text.count(anchor)==1
    text=text.replace(anchor,anchor+'''
#if UFC3_DEKO3D
        // Test shaders must never carry into the title's newly bound ring.
        vs_=nullptr; ps_=nullptr; vs_microcode_.clear(); vs_physical_=0;
#endif''')
    anchor='''    const rex::x360::EntradaShader* entry = ufc3::shaders::Global().Identificar(type == 0, physical, microcode_);'''
    assert text.count(anchor)==1
    text=text.replace(anchor,anchor+'''
    const auto bootstrap_id=ufc3::shaders::bootstrap::Find(type==0,microcode_);
    if (entry && bootstrap_id<6)
      bootstrap_stage_bits_.fetch_or(1u<<bootstrap_id,std::memory_order_release);''')
    text=text.replace('(physical+512)|2','(physical+2048)|2')
    text=text.replace('words[128]', 'words[512]').replace('words[129]', 'words[513]')
    text=text.replace('physical + 516','physical + 2052')
    return text
