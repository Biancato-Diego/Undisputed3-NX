"""Low-overhead, ring-thread-only diagnostics; never change rendering decisions."""
def replace_once(s, old, new):
    assert s.count(old)==1, (old[:100], s.count(old))
    return s.replace(old,new,1)

def include(s):
    return '#include "performance_measurements.inc"\n'+s

def gpu(s):
    s=include(s)
    s=replace_once(s,'      REXLOG_INFO("[gpu] deko3d renderer backend up',
      '      if (ufc3::gpu::measure::Start()) REXLOG_INFO("[measure] local diagnostic session: {}", ufc3::gpu::measure::recorder.folder);\n'
      '      else REXLOG_WARN("[measure] storage unavailable; gameplay continues without CSV diagnostics");\n'
      '      REXLOG_INFO("[gpu] deko3d renderer backend up')
    s=replace_once(s,'        std::unique_lock<std::mutex> lock(ring_mutex_);',
      '        ufc3::gpu::measure::Scope measured_wait(ufc3::gpu::measure::RingWait);\n'
      '        std::unique_lock<std::mutex> lock(ring_mutex_);')
    s=replace_once(s,'      while (reader.Pending()) {',
      '      {\n      ufc3::gpu::measure::Scope measured_parse(ufc3::gpu::measure::RingParse);\n'
      '      while (reader.Pending()) {')
    s=replace_once(s,'      read = reader.pos;\n#if UFC3_DEKO3D',
      '      }\n      ufc3::gpu::measure::recorder.Batch((reader.pos-read)&reader.mask);\n'
      '      read = reader.pos;\n#if UFC3_DEKO3D')
    s=replace_once(s,'        destinos_->EsperarSubidas();',
      '        ufc3::gpu::measure::Scope measured_upload(ufc3::gpu::measure::UploadDrain);\n'
      '        destinos_->EsperarSubidas();')
    # This scope includes satisfied comparisons as well as real waits. It is a
    # nested wall-time subset of RingParse, not an extra cost to add to it.
    start=s.index('      case xenos::PM4_WAIT_REG_MEM:')
    end=s.index('      case xenos::PM4_REG_RMW:',start)
    part=s[start:end]
    part=replace_once(part,'        if (count < 5) break;',
      '        if (count < 5) break;\n'
      '        ufc3::gpu::measure::Scope measured_register_wait(ufc3::gpu::measure::RegisterWait);')
    s=s[:start]+part+s[end:]
    s=replace_once(s,'          destinos_->Copiar(rex::x360::LeerRegistrosCopia(registers_.data()));',
      '          ufc3::gpu::measure::Scope measured_copy_dispatch(ufc3::gpu::measure::CopyDispatch,(++measure_copy_count_%120)==0,120);\n'
      '          destinos_->Copiar(rex::x360::LeerRegistrosCopia(registers_.data()));')
    s=replace_once(s,'        Draw();',
      '        ufc3::gpu::measure::Scope measured_draw_dispatch(ufc3::gpu::measure::DrawDispatch,(++measure_draw_count_%120)==0,120);\n        Draw();')
    for case in ('PM4_IM_LOAD','PM4_IM_LOAD_IMMEDIATE'):
      marker='      case xenos::'+case+': {'
      s=replace_once(s,marker,marker+'\n        ufc3::gpu::measure::Scope measured_shader_dispatch(ufc3::gpu::measure::ShaderDispatch,(++measure_shader_count_%120)==0,120);')
    return replace_once(s,'  uint64_t reg_mem_waits_ = 0, reg_mem_wait_ns_ = 0;',
      '  uint64_t measure_draw_count_=0,measure_copy_count_=0,measure_shader_count_=0;\n  uint64_t reg_mem_waits_ = 0, reg_mem_wait_ns_ = 0;')

def textures(s):
    s=include(s)
    return replace_once(s,'      // Resolved textures report their size like any other',
      '      ufc3::gpu::measure::recorder.Sample(base & 0x1FFFFFFF);\n'
      '      // Resolved textures report their size like any other')

def destinos(s):
    s=include(s)
    s=replace_once(s,'  if(double(dibujos)/fotogramas>=800.0)Ufc3RequestFightSample();',
      '  // Wait for six consecutive combat-like 60Hz windows, avoiding walkouts.\n'
      '  static unsigned cpu_fight_windows=0;\n'
      '  const bool cpu_combat=double(dibujos)/fotogramas>=800.0 && ufc3::gpu::overlay::active_fps_target.load()==60;\n'
      '  cpu_fight_windows=cpu_combat?std::min(cpu_fight_windows+1,6u):0u;\n'
      '  if(cpu_fight_windows>=6)Ufc3RequestFightSample();')
    s=replace_once(s,'                          (reg.rb_copy_dest_pitch >> 16) & 0x3FFF, reg.rb_copy_dest_info, bytes_texel});',
      '                          (reg.rb_copy_dest_pitch >> 16) & 0x3FFF, reg.rb_copy_dest_info, bytes_texel});\n'
      '  ufc3::gpu::measure::recorder.Queue({reg.rb_copy_dest_base & 0x1FFFFFFF, ancho, alto, reg.rb_copy_dest_pitch, reg.rb_copy_dest_info,\n'
      '    x0, y0, uint32_t(dx), uint32_t(dy), uint64_t(reinterpret_cast<uintptr_t>(&imagen)), imagen.version, trabajo_}, uint64_t(ancho)*alto*bytes_texel);')
    s=replace_once(s,'  uint8_t* const fisica = memoria_->TranslatePhysical(0);\n  const auto& tabla = TablaMosaico2DTexel4();',
      '  ufc3::gpu::measure::Scope measured_readback(ufc3::gpu::measure::ReadbackCpu);\n'
      '  uint8_t* const fisica = memoria_->TranslatePhysical(0);\n  const auto& tabla = TablaMosaico2DTexel4();')
    s=replace_once(s,'  for (const LecturaDk& p : l.pendientes) {',
      '  for (const LecturaDk& p : l.pendientes) {\n'
      '    ufc3::gpu::measure::recorder.Writeback(p.base & 0x1FFFFFFF);')
    marker='  const auto us = [&](uint32_t e) { return dibujos ? double(ns_etapas_[e] - informe_etapas_[e]) / double(dibujos) / 1e3 : 0.0; };'
    block='''  // CSV timing is inclusive wall time; no new GPU timestamp/fence is issued.
  if (ufc3::gpu::measure::recorder.enabled) {
    ufc3::gpu::measure::Frame f;
    f.seconds=segundos; f.frames=fotograma_-informe_fotogramas_; f.draws=dibujos;
    f.copies=copias_-informe_copias_; f.clears=borrados_+borrados_profundidad_-informe_borrados_;
    f.readbacks=lecturas_escritas_-informe_lecturas_;
    f.gpu=double(gpu_ns_-informe_gpu_ns_)/1e6/fotogramas;
    f.gap=ms(kGpuHuecoEntreTrabajos);
    f.fence=double(nucleo_.NsEsperandoValla()-informe_espera_ns_)/1e6/fotogramas;
    for(unsigned i=0;i<6;++i)f.draw_cpu_us[i]=dibujos?double(ns_etapas_[i]-informe_etapas_[i])/double(dibujos)/1e3:0;
    for(unsigned i=0;i<3;++i)f.fsr_ms[i]=double(fsr_gpu_ns_[i]-informe_fsr_gpu_ns_[i])/1e6/fotogramas;
    f.target=ufc3::gpu::overlay::active_fps_target.load();f.width=fsr_input_w_;f.height=fsr_input_h_;
    f.fxaa=ufc3::gpu::overlay::fxaa.load();f.fsr=ufc3::gpu::overlay::fsr.load();
    f.filter=ufc3::gpu::overlay::bilinear.load();f.textures=ufc3::gpu::overlay::texture_quality.load();
    f.queued=ufc3::gpu::overlay::queued_frames.load();f.vsync=ufc3::gpu::overlay::vsync.load();
    f.skip=ufc3::gpu::overlay::output_frameskip.load();f.menu=ufc3::gpu::overlay::visible.load();
    f.capture=ufc3::gpu::capture::requested;f.detail=perfil_informes_+(uint64_t(Ufc3CpuSamplingState())<<8);
    f.crowd=ufc3::gpu::overlay::crowd.load();f.edge_aa=ufc3::gpu::overlay::edge_aa.load();
    f.fsr_mode=fsr_mode_;f.fsr_active=fsr_active_;f.out_width=fsr_output_w_;f.out_height=fsr_output_h_;
    f.detail_active=perfilando_||perfil_pendiente_||Ufc3CpuSamplingState()==1;
    if (!ufc3::gpu::measure::recorder.Record(f) && ufc3::gpu::measure::recorder.failed)
      REXLOG_WARN("[measure] CSV write failed; diagnostic disabled, gameplay unchanged");
  }
'''
    return replace_once(s,marker,block+marker)
