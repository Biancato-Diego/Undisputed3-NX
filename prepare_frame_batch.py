"""Reuse immutable fetch layouts and identical emitted buffer bindings.
Inspired by F-Cry3-NX v1.2; adapted to UFC3's descriptor and instance ABI.
"""
from prepare_material_formats import once

def header(t):
 t=once(t,'#include "frame_pipeline.inc"','#include "frame_pipeline.inc"\n#include "frame_batch.inc"')
 t=once(t,'#include "frame_batch.inc"','#include "frame_batch.inc"\n#include "shader_metadata.inc"')
 t=once(t,'  std::unordered_map<const EntradaShader*, InfoShader> info_shaders_;','  std::unordered_map<const EntradaShader*, InfoShader> info_shaders_;\n  ufc3::gpu::RecentMetadata<EntradaShader,InfoShader> info_hot_;')
 t=once(t,'  uint32_t n_atributos = 0;','  mutable ufc3::gpu::batch::ManualPlan manual_plan;\n  mutable ufc3::gpu::batch::DescriptorUpload manual_upload;\n  uint32_t n_atributos = 0;')
 t=once(t,'    bool valido = false;','    ufc3::gpu::batch::Bindings<16> vertex_bindings;\n    uint64_t bindings_pass=~uint64_t(0);\n    bool valido = false;')
 return once(t,'  uint64_t ns_grabando_ = 0;','  uint64_t batch_plans_=0,batch_fetch_hits_=0,batch_upload_hits_=0,batch_bind_hits_=0;\n  ufc3::gpu::batch::Family family_cost_;\n  uint64_t ns_grabando_ = 0;')

def draws(t):
 t=once(t,'  InfoShader& info = info_shaders_[&entrada];','  InfoShader& info = info_hot_.Get(&entrada,info_shaders_);')
 # A manual fetch can be patched into a different instruction position.
 # Hash every patched word, not just the old declaration's positions.
 t=once(t,'  const uint64_t clave = XXH3_64bits_withSeed(palabras.data(), n * sizeof(uint32_t), uint64_t(uintptr_t(p.vs)));','  const uint64_t base_key = XXH3_64bits_withSeed(palabras.data(), n * sizeof(uint32_t), uint64_t(uintptr_t(p.vs)));\n  const uint64_t clave = XXH3_64bits_withSeed(parcheado.data(),parcheado.size()*sizeof(uint32_t),base_key);')
 anchor='''  // --- Render targets and what can be skipped'''
 t=once(t,anchor,'''  auto resolve_manual=[&](const EntradaShader* shader,uint32_t ordinal,ufc3::gpu::manual::Fetch& fetch){
    if(shader!=p.vs)return ufc3::gpu::manual::Resolve(shader->microcodigo,p.vs_microcodigo,shader->elementos,ordinal,fetch);
    auto& plan=entrada->manual_plan;
    if(!plan.ready){plan.Build(shader->microcodigo,p.vs_microcodigo,shader->elementos);++batch_plans_;}
    else ++batch_fetch_hits_;
    return plan.Get(ordinal,fetch);
  };
'''+anchor)
 t=once(t,'ufc3::gpu::manual::Resolve(e->microcodigo,p.vs_microcodigo,e->elementos,ordinal,fetch)','resolve_manual(e,ordinal,fetch)')
 t=once(t,'ufc3::gpu::manual::Resolve(e->microcodigo, p.vs_microcodigo,\n                                      e->elementos, ordinal, fetch)','resolve_manual(e,ordinal,fetch)')
 anchor='''    const deko::Subida s = nucleo_.Reservar(sizeof(descriptores_manuales), DK_UNIFORM_BUF_ALIGNMENT);
    if (!s) return Rechazar(13, "no upload space for manual fetch descriptors");
    std::memcpy(s.cpu, descriptores_manuales, sizeof(descriptores_manuales));
    dkCmdBufBindUniformBuffer(cmd, DkStage_Vertex, 3, s.gpu, sizeof(descriptores_manuales));'''
 t=once(t,anchor,'''    auto& previous=entrada->manual_upload;
    if(previous.Matches(trabajo_,descriptores_manuales)){
      ++batch_upload_hits_;
      dkCmdBufBindUniformBuffer(cmd,DkStage_Vertex,3,previous.address,sizeof(descriptores_manuales));
    }else{
      const deko::Subida s=nucleo_.Reservar(sizeof(descriptores_manuales),DK_UNIFORM_BUF_ALIGNMENT);
      if(!s)return Rechazar(13,"no upload space for manual fetch descriptors");
      std::memcpy(s.cpu,descriptores_manuales,sizeof(descriptores_manuales));
      previous.Store(trabajo_,s.gpu,descriptores_manuales);
      dkCmdBufBindUniformBuffer(cmd,DkStage_Vertex,3,s.gpu,sizeof(descriptores_manuales));
    }''')
 anchor='  if (vs != g_.vs || fs != g_.ps || gs != g_.gs) {'
 t=once(t,anchor,'''  if(!g_.valido||g_.bindings_pass!=g_.pase_serie||g_.entrada!=entrada||vs!=g_.vs||fs!=g_.ps||gs!=g_.gs){
    g_.vertex_bindings.Clear();g_.bindings_pass=g_.pase_serie;
  }
'''+anchor)
 t=once(t,'    dkCmdBufBindVtxBuffers(cmd, uint32_t(b), &bufers[b], 1);','    if(g_.vertex_bindings.Changed(uint32_t(b),bufers[b].addr,bufers[b].size))dkCmdBufBindVtxBuffers(cmd,uint32_t(b),&bufers[b],1);\n    else ++batch_bind_hits_;')
 anchor='  ns_grabando_ += deko::AhoraNs() - inicio_ns - (nucleo_.NsEsperandoValla() - espera_inicio_ns);'
 t=once(t,anchor,'''  const uint64_t record_ns=deko::AhoraNs()-inicio_ns-(nucleo_.NsEsperandoValla()-espera_inicio_ns);
  ns_grabando_+=record_ns;
  // One frame in 120; fixed capacity, no allocation or per-draw disk output.
  if(family_cost_.frame!=fotograma_){
    for(unsigned rank=0;rank<4&&family_cost_.used;++rank){
      unsigned top=0;for(unsigned i=1;i<family_cost_.used;++i)if(family_cost_.rows[i].ns>family_cost_.rows[top].ns)top=i;
      const auto f=family_cost_.rows[top];
      REXLOG_INFO("[fight-family] frame={} VS={} PS={} draws={} CPU-us={}; sampled frame, GPU waits excluded",family_cost_.frame,f.vs,f.ps,f.draws,f.ns/1000);
      family_cost_.rows[top]=family_cost_.rows[--family_cost_.used];
    }
    family_cost_.used=0;family_cost_.frame=fotograma_;
  }
  if(fotograma_%120==0)family_cost_.Add(p.vs->numero,ps?uint32_t(ps->numero):~0u,record_ns);''')
 return t

def destinos(t):
 anchor='  X360_INFORME("[cpu-upload] packet checks='
 return once(t,anchor,'''  X360_INFORME("[cpu-batch] layouts-built={} fetch-reuses={} descriptor-upload-reuses={} vertex-bind-reuses={}; live geometry retained",batch_plans_,batch_fetch_hits_,batch_upload_hits_,batch_bind_hits_);
  batch_plans_=batch_fetch_hits_=batch_upload_hits_=batch_bind_hits_=0;
'''+anchor)

def gpu(t):
 t=once(t,'#include "pm4_constant_block.inc"','#include "pm4_constant_block.inc"\nextern "C" void Ufc3ReportCpuBulk();\nextern "C" void Ufc3ReportFenceWait();')
 return once(t,'    REXLOG_INFO("[pm4-constants] exact bulk words=', '    Ufc3ReportCpuBulk();\n    Ufc3ReportFenceWait();\n    REXLOG_INFO("[pm4-constants] exact bulk words=')
