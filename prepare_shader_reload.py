from prepare_material_formats import once

def patch(t):
 t=once(t,'#include "shader_state.inc"','#include "shader_state.inc"\n#include "shader_reload.inc"')
 anchor='  void ShaderLoaded(uint32_t type, uint32_t physical) {'
 block='\n    struct CpuTimer {\n      Clock::time_point begin; uint64_t& total;\n      ~CpuTimer(){total+=uint64_t(std::chrono::duration_cast<std::chrono::nanoseconds>(Clock::now()-begin).count());}\n    } timer{Clock::now(),shader_reload_ns_};\n    // Re-identification has no guest-visible side effects for an exact repeat.\n    if(type==0 && ufc3::gpu::shader_reload::Reuse(vs_!=nullptr,microcode_,vs_microcode_)) {\n      vs_physical_=physical;++shader_reload_vs_skipped_;return;\n    }\n    if(type==1 && ufc3::gpu::shader_reload::Reuse(ps_!=nullptr,microcode_,ps_microcode_)) {\n      ++shader_reload_ps_skipped_;return;\n    }\n    ++shader_reload_identified_;\n'
 t=once(t,anchor,anchor+block)
 t=once(t,'      ps_ = entry;\n      return;','      ps_ = entry;\n      ps_microcode_ = microcode_;\n      return;')
 anchor='  std::vector<uint32_t> microcode_;'
 t=once(t,anchor,'  std::vector<uint32_t> ps_microcode_;\n  uint64_t shader_reload_vs_skipped_=0,shader_reload_ps_skipped_=0,shader_reload_identified_=0,shader_reload_ns_=0;\n'+anchor)
 anchor='    const ufc3::shaders::Estadisticas s = ufc3::shaders::Global().estadisticas();'
 t=once(t,anchor,'    REXLOG_INFO("[shader-reload] interval exact repeats skipped VS={} PS={}; identification calls={} CPU-ms={:.2f}",shader_reload_vs_skipped_,shader_reload_ps_skipped_,shader_reload_identified_,double(shader_reload_ns_)/1e6);\n    shader_reload_vs_skipped_=shader_reload_ps_skipped_=shader_reload_identified_=shader_reload_ns_=0;\n'+anchor)
 return t
