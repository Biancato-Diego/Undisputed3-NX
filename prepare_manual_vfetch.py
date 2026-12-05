"""Bridge UFC3 computed-index vertex fetches to native storage buffers.

Slots 0..95 retain the SDK meaning. Slots 96..127 encode the original
declaration ordinal; the draw resolves its patched fetch and UBO descriptor.
"""
def replace(text, old, new):
    assert text.count(old) == 1, (old[:100], text.count(old))
    return text.replace(old, new)


def patch_glsl(text):
    assert text.count('slot > 95') == 2
    return text.replace('slot > 95', 'slot > 127').replace('g_vf<ranura> en 0-15', 'g_vf<ranura> en 0-127')


def patch_draws(text):
    text = replace(text, '    case 25:  // k_16_16', '''    case 17:  // Xenos low-to-high 10,11,11: expanded before upload, NOT Maxwell 11,11,10
      if (entrada_entera) return false;
      tamano = DkVtxAttribSize_4x32;
      tipo = DkVtxAttribType_Float;
      return true;
    case 25:  // k_16_16''')
    text = replace(text, '#include <rex/x360/xenos.h>', '#include <rex/x360/xenos.h>\n#include "manual_vfetch.inc"')
    text = replace(text, '  uint32_t ubicaciones_usadas = 0;\n  for (const ElementoVertice& elemento : vs.elementos) {', '''  uint32_t ubicaciones_usadas = 0;
  const InfoShader& info_manual = InfoDe(vs);
  uint32_t ordinal_manual = 0;
  for (const ElementoVertice& elemento : vs.elementos) {
    const uint32_t ordinal = ordinal_manual++;
    if (ufc3::gpu::manual::Uses(info_manual.buffers, info_manual.slots_vf, ordinal))
      continue;  // This element is fetched with a computed index, not a vertex attribute.''')
    text = replace(text, '    uint32_t enlace = 0;\n    while (enlace < entrada.enlaces.size()', '''    const bool expandir = formato == 17;
    const uint32_t ranura_enlace = expandir ? 128 + ordinal : ranura;
    uint32_t enlace = 0;
    while (enlace < entrada.enlaces.size()''')
    text = replace(text, 'entrada.enlaces[enlace].ranura != ranura)', 'entrada.enlaces[enlace].ranura != ranura_enlace)')
    text = replace(text, '      entrada.enlaces.push_back({ranura, zancada});', '      entrada.enlaces.push_back({ranura_enlace, expandir ? 16u : zancada});')
    text = replace(text, '    a.offset = uint32_t(offset);', '    a.offset = expandir ? 0 : uint32_t(offset);')
    text = replace(text, 'entrada.lista.push_back({uint32_t(ubicacion), enlace, uint32_t(offset)});', 'entrada.lista.push_back({uint32_t(ubicacion), enlace, expandir ? 0u : uint32_t(offset)});')
    text = replace(text, '  std::array<Origen, 16> origenes{};', '''  std::array<Origen, 16> origenes{};
  std::array<std::vector<uint8_t>, 16> vertices_expandidos;''')
    text = replace(text, '    const uint32_t d0 = r[kRegFetch + enlace.ranura * 2];', '''    if (enlace.ranura >= 128) {
      ufc3::gpu::manual::Fetch fetch{};
      if (!ufc3::gpu::manual::Resolve(p.vs->microcodigo, p.vs_microcodigo,
                                    p.vs->elementos, enlace.ranura - 128, fetch) || fetch.format != 17)
        return Rechazar(64, "invalid packed 10/11/11 vertex input");
      const uint32_t f0 = r[kRegFetch + fetch.slot * 2], f1 = r[kRegFetch + fetch.slot * 2 + 1];
      const uint32_t base = f0 & 0x1FFFFFFC, bytes = ((f1 >> 2) & 0xFFFFFF) * 4;
      const uint64_t begin = uint64_t(vmin) * fetch.stride + fetch.offset;
      const uint64_t end = uint64_t(vmax) * fetch.stride + fetch.offset + 4;
      if ((f0 & 3) != uint32_t(xenos::FetchConstantType::kVertex) || end > bytes ||
          uint64_t(base) + bytes > kMemoriaFisica)
        return Rechazar(65, "packed 10/11/11 vertices outside source buffer");
      auto& converted = vertices_expandidos[b];
      converted.resize(size_t(vertices) * 16);
      const auto* source = memoria_->TranslatePhysical(base) + begin;
      for (uint32_t vertex = 0; vertex < vertices; ++vertex) {
        const uint32_t word = ufc3::gpu::manual::ReadWord(source + uint64_t(vertex) * fetch.stride, f1 & 3);
        float values[4]; ufc3::gpu::manual::Expand17(word, fetch.sign, fetch.integer, values);
        std::memcpy(converted.data() + size_t(vertex) * 16, values, 16);
      }
      origenes[b] = {converted.data(), static_cast<xenos::Endian>(0), uint32_t(converted.size())};
      bytes_vertices += uint32_t(converted.size());
      continue;
    }
    const uint32_t d0 = r[kRegFetch + enlace.ranura * 2];''')
    # Converted vectors are transient: never reuse a pointer-only upload dedupe entry.
    text = replace(text, '    if (geometria_.activo()) {\n      const deko::AlmacenGeometria::Resultado en_almacen', '    if (vertices_expandidos[b].empty() && geometria_.activo()) {\n      const deko::AlmacenGeometria::Resultado en_almacen')
    text = replace(text, '    if (dedupe_.Buscar(direccion, origen.bytes, uint32_t(origen.orden), ya)) {', '    if (vertices_expandidos[b].empty() && dedupe_.Buscar(direccion, origen.bytes, uint32_t(origen.orden), ya)) {')
    text = replace(text, '    dedupe_.Anotar(direccion, origen.bytes, uint32_t(origen.orden), uint64_t(s.gpu));', '    if (vertices_expandidos[b].empty()) dedupe_.Anotar(direccion, origen.bytes, uint32_t(origen.orden), uint64_t(s.gpu));')
    text = replace(text, '  bool bloque_halo = false;', '''  bool bloque_halo = false, bloque_manual = false;
  uint32_t descriptores_manuales[32][4]{};''')
    text = replace(text, '    bloque_halo |= (info.ubos >> 3) & 0x1;', '''    bool shader_manual = false;
    for (uint32_t b = 0; b < 16; ++b)
      shader_manual |= ((info.buffers >> b) & 1) && info.slots_vf[b] >= 96;
    if (shader_manual && (!e->vertices || !(info.ubos & 8)))
      return Rechazar(61, "manual vertex fetch requires VS descriptor block 3");
    bloque_manual |= shader_manual;
    bloque_halo |= !shader_manual && ((info.ubos >> 3) & 0x1);''')
    text = replace(text, '      const uint32_t slot = info.slots_vf[b];', '''      uint32_t slot = info.slots_vf[b];
      const bool manual = slot >= 96;
      if (manual) {
        const uint32_t ordinal = slot - 96;
        ufc3::gpu::manual::Fetch fetch{};
        if (!ufc3::gpu::manual::Resolve(e->microcodigo, p.vs_microcodigo,
                                      e->elementos, ordinal, fetch))
          return Rechazar(62, "invalid patched manual vertex fetch descriptor");
        slot = fetch.slot;
        descriptores_manuales[ordinal][0] = (fetch.format << 8) | (fetch.sign << 16) | (fetch.integer << 17);
        descriptores_manuales[ordinal][1] = uint32_t(fetch.offset);
        descriptores_manuales[ordinal][2] = fetch.stride;
        descriptores_manuales[ordinal][3] = CodigoRemapeo(fetch.original_swizzle, fetch.swizzle);
      }''')
    text = replace(text, '      if (bytes && e->vertices && info.zancada_vf[b]) {', '      if (bytes && !manual && e->vertices && info.zancada_vf[b]) {')
    text = replace(text, '      bytes = std::min<uint32_t>(bytes, 4u << 20);', '''      if (manual && bytes > (4u << 20))
        return Rechazar(63, "manual vertex buffer exceeds upload limit");
      bytes = std::min<uint32_t>(bytes, 4u << 20);''')
    text = replace(text, 'bytes_buferes_vf + (bloque_halo ? 2 * DK_UNIFORM_BUF_ALIGNMENT : 0);', '''bytes_buferes_vf + (bloque_halo ? 2 * DK_UNIFORM_BUF_ALIGNMENT : 0) +
                              (bloque_manual ? sizeof(descriptores_manuales) + DK_UNIFORM_BUF_ALIGNMENT : 0);''')
    text = replace(text, '  cortar_sub(1);\n\n  // --- Framing', '''  if (bloque_manual) {
    const deko::Subida s = nucleo_.Reservar(sizeof(descriptores_manuales), DK_UNIFORM_BUF_ALIGNMENT);
    if (!s) return Rechazar(13, "no upload space for manual fetch descriptors");
    std::memcpy(s.cpu, descriptores_manuales, sizeof(descriptores_manuales));
    dkCmdBufBindUniformBuffer(cmd, DkStage_Vertex, 3, s.gpu, sizeof(descriptores_manuales));
    static bool registrado = false;
    if (!registrado) {
      registrado = true;
      REXLOG_INFO("UFC3 computed-index vertex fetch: native buffers and 32 descriptors bound");
    }
  }
  cortar_sub(1);

  // --- Framing''')
    return text
