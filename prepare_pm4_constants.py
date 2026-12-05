from prepare_material_formats import once
def patch(t):
 t=once(t,'#include "shader_reload.inc"','#include "shader_reload.inc"\n#include "pm4_constant_block.inc"')
 anchor='  // Register writes from the ring, with the side effects the game relies on.'
 t=once(t,anchor,'''  bool WriteConstantBlock(Reader& input,uint32_t index,uint32_t count){
#if UFC3_DEKO3D
    if(!ufc3::gpu::pm4::Range(index,count))return false;
    if(ufc3::gpu::pm4::Write(input,registers_.data(),generacion_constantes_vs_,generacion_constantes_ps_,generacion_fetch_,index,count)){
      pm4_constant_words_+=count;++pm4_constant_blocks_;return true;
    }
#endif
    return false;
  }
  uint64_t pm4_constant_words_=0,pm4_constant_blocks_=0;

'''+anchor)
 t=once(t,'        const bool one_register = (packet >> 15) & 0x1;','        const bool one_register = (packet >> 15) & 0x1;\n        if(!one_register && WriteConstantBlock(data,index,count))break;')
 t=once(t,'          const uint32_t index = base + (type_index & 0x7FF);\n          for (uint32_t i = 1;', '          const uint32_t index = base + (type_index & 0x7FF);\n          if(WriteConstantBlock(data,index,count-1))break;\n          for (uint32_t i = 1;')
 t=once(t,'        const uint32_t index = data.Read() & 0xFFFF;\n        for (uint32_t i = 1;', '        const uint32_t index = data.Read() & 0xFFFF;\n        if(WriteConstantBlock(data,index,count-1))break;\n        for (uint32_t i = 1;')
 anchor='          const uint32_t index = base + (type_index & 0x7FF);\n          for (uint32_t i = 0; i < n;'
 t=once(t,anchor,'''          const uint32_t index = base + (type_index & 0x7FF);
          Reader constants;constants.base=source;constants.end=n;
          if(WriteConstantBlock(constants,index,n))break;
          for (uint32_t i = 0; i < n;''')
 anchor='    REXLOG_INFO("[shader-reload] interval exact repeats'
 return once(t,anchor,'''    REXLOG_INFO("[pm4-constants] exact bulk words={} blocks={} VS/PS/fetch generations preserved; side-effect registers use original path",pm4_constant_words_,pm4_constant_blocks_);
    pm4_constant_words_=pm4_constant_blocks_=0;
'''+anchor)
