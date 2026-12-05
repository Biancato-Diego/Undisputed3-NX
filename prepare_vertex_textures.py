from prepare_material_formats import once
def patch(t):
 t=once(t,'RenderDk::InfoShader& RenderDk::InfoDe(const EntradaShader& entrada) {',
        '''// Cache reflected vertex texture slots alongside InfoDe's shader metadata.
static std::unordered_map<uint64_t,uint32_t> vertex_texture_masks;
RenderDk::InfoShader& RenderDk::InfoDe(const EntradaShader& entrada) {''')
 assert t.count('    info.ubos = g.ubos;')==2
 t=t.replace('    info.ubos = g.ubos;',
             '    if(entrada.vertices)vertex_texture_masks[info.huella]=g.texturas;\n    info.ubos = g.ubos;')
 anchor='  cortar_etapa(1);'
 t=once(t,anchor,'''  // Vertex and fragment samplers are distinct GPU stages and need distinct
  // reciprocal sizes/sign descriptors even when their fetch slot is the same.
  std::array<DkResHandle,32> vertex_textures{};
  uint32_t vertex_count=0;
  float vertex_sizes[32]{};
  uint32_t vertex_signs[32]{};
  for(const SamplerShader& sampler:p.vs->samplers) {
    const uint32_t slot=sampler.registro;
    if(slot>=32 || !(vertex_texture_masks.at(InfoDe(*p.vs).huella)&(1u<<slot)))continue;
    const uint32_t* fetch=r+kRegFetch+slot*6;
    uint32_t width=0,height=0;bool point=false;uint64_t valid_until=0;
    const uint32_t image=PrepararTextura(fetch,sampler.tipo,width,height,point,valid_until);
    vertex_textures[slot]=dkMakeTextureHandle(image,SamplerDe(fetch,point));
    vertex_count=std::max(vertex_count,slot+1);
    if(slot<16){vertex_sizes[slot*2]=width?1.0f/width:0;vertex_sizes[slot*2+1]=height?1.0f/height:0;}
    vertex_signs[slot]=PalabraSignos(fetch);
  }
'''+anchor)
 t=once(t,'bytes_buferes_vf + (bloque_halo ?',
        'bytes_buferes_vf + (vertex_count ? kUboBytesCompartidas+DK_UNIFORM_BUF_ALIGNMENT : 0) + (bloque_halo ?')
 anchor='  // --- The draw\n'
 return once(t,anchor,'''  if(vertex_count) {
    uint32_t vertex_shared[kPalabrasCompartidas];
    std::memcpy(vertex_shared,compartidas,sizeof(vertex_shared));
    std::memcpy(vertex_shared+kPalabraInvTamano,vertex_sizes,sizeof(vertex_sizes));
    std::memcpy(vertex_shared+kPalabraSignos,vertex_signs,sizeof(vertex_signs));
    const deko::Subida upload=nucleo_.Reservar(sizeof(vertex_shared),DK_UNIFORM_BUF_ALIGNMENT);
    if(!upload)return Rechazar(69,"vertex texture constants exceed upload space");
    std::memcpy(upload.cpu,vertex_shared,sizeof(vertex_shared));
    dkCmdBufBindTextures(cmd,DkStage_Vertex,0,vertex_textures.data(),vertex_count);
    dkCmdBufBindUniformBuffer(cmd,DkStage_Vertex,2,upload.gpu,sizeof(vertex_shared));
    g_.ubo[2]=0; // restore the shared default on the next draw, including untextured VS
  }
'''+anchor)
