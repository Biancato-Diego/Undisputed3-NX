"""Native R8 and RG16 resolve images, channel mapping and guest readback."""
def once(text,old,new):
    assert text.count(old)==1,(old[:90],text.count(old))
    return text.replace(old,new)

def patch_destinos(text):
    text=once(text,'} else if (!CopiaComoRgba8(formato_destino)) {',
              '} else if (!CopiaComoRgba8(formato_destino) && formato_destino != 2 && formato_destino != 25) {')
    text=once(text,'const DkImageFormat formato_host = profundidad',
              'const DkImageFormat formato_host = !profundidad && formato == 2 ? DkImageFormat_R8_Unorm\n                                     : !profundidad && formato == 25 ? DkImageFormat_RG16_Unorm\n                                     : profundidad')
    text=once(text,'                                                                                     pitch_destino, 2));',
              '                                                                                     pitch_destino, formato_destino == 2 ? 0 : 2));')
    text=once(text,'  const bool flotante = imagen.formato == DkImageFormat_RGBA16_Float;\n  if (maximo',
              '  const bool flotante = imagen.formato == DkImageFormat_RGBA16_Float;\n  const bool r8 = imagen.formato == DkImageFormat_R8_Unorm;\n  const bool rg16 = imagen.formato == DkImageFormat_RG16_Unorm;\n  if (maximo')
    text=once(text,'(imagen.formato != DkImageFormat_RGBA8_Unorm && !flotante)',
              '(imagen.formato != DkImageFormat_RGBA8_Unorm && !flotante && !r8 && !rg16)')
    text=once(text,'  const uint32_t bytes_texel = flotante ? 8 : 4;',
              '  const uint32_t bytes_texel = flotante ? 8 : r8 ? 1 : 4;')
    text=once(text,'    if (p.bytes_texel == 8) {', '''    const uint32_t guest_format = (p.info >> 7) & 63;
    if (guest_format == 2 || guest_format == 25) {
      const uint32_t log2 = guest_format == 2 ? 0 : 2;
      const uint32_t bytes = 1u << log2;
      const uint32_t byte_xor = uint32_t(orden) == 1 ? 1 : uint32_t(orden) == 2 ? 3 : uint32_t(orden) == 3 ? 2 : 0;
      for (uint32_t y = 0; y < p.alto; ++y) for (uint32_t x = 0; x < p.ancho; ++x) {
        const uint32_t tx = uint32_t(p.x0) + x, ty = uint32_t(p.y0) + y;
        if (tx >= p.pitch || (p.alto_destino && ty >= p.alto_destino)) continue;
        const uint64_t destination = uint64_t(p.base & 0x1FFFFFFF) +
            uint32_t(DesplazamientoMosaico2D(int32_t(tx), int32_t(ty), p.pitch, log2));
        const auto* source = datos + (size_t(y) * p.ancho + x) * bytes;
        // One R8 texel or two little-endian 16-bit channels; swap guest bytes
        // within aligned dwords, including adjacent R8 texels.
        for (uint32_t b = 0; b < bytes; ++b) {
          const uint64_t address = (destination + b) ^ byte_xor;
          if (address < kMemoriaFisica) fisica[address] = source[b];
        }
      }
      ++lecturas_escritas_;
      continue;
    }
    if (p.bytes_texel == 8) {''')
    return text

def patch_texturas(text):
    old='return VistaDe(*resuelta, swizzle, resuelta->intercambio_rb ? kSwizzleBGRA : kSwizzleRGBA, gamma);'
    text=once(text,old,'''const uint16_t channels = resuelta->formato == DkImageFormat_R8_Unorm ? kSwizzleRRRR
                              : resuelta->formato == DkImageFormat_RG16_Unorm ? kSwizzleRGGG
                              : resuelta->intercambio_rb ? kSwizzleBGRA : kSwizzleRGBA;
      return VistaDe(*resuelta, swizzle, channels, gamma);''')
    return text
