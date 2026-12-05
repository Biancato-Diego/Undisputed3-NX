// Native frames bypass FSR. Never downsample a720p picture to claim lower-cost rendering.
const bool fsr_upscale=ufc3::gpu::overlay::fsr.load()&&ancho<ancho_salida&&alto<alto_salida;
fsr_input_w_=ancho;fsr_input_h_=alto;fsr_output_w_=ancho_salida;fsr_output_h_=alto_salida;fsr_active_=false;
const int fsr_diagnostic=ufc3::gpu::overlay::fsr_diagnostic.load();
// EASU without sharpening can write straight to the output when no final
// grading is required. Preserve the prepass's AA/gamma and the full RCAS path.
const bool fsr_direct_output=fsr_diagnostic==3&&!graduacion_;
fsr_mode_=uint32_t(fsr_diagnostic);
if(fsr_upscale&&fsr_diagnostic!=1){
 if(!fsr_attempted_){
  fsr_attempted_=true;
  fsr_loaded_=nucleo_.CargarShader(fsr_easu_shader_,ufc3::gpu::fsr::easu,"AMD FSR1 EASU");
  nucleo_.InvalidarCodigoSiHaceFalta();
  if(!fsr_loaded_)REXLOG_ERROR("[fsr] shader load failed; fallback to original scaling");
 }
 auto ensure=[&](ImagenDk& image,unsigned w,unsigned h,const char* name){
  if(image.viva&&(image.ancho!=w||image.alto!=h))DestruirImagen(image);
  return image.viva||CrearImagen(image,DkImageType_2D,DkImageFormat_RGBA8_Unorm,w,h,1,1,DkImageFlags_UsageRender,name);
 };
 const auto constants=nucleo_.Reservar(2*DK_UNIFORM_BUF_ALIGNMENT,DK_UNIFORM_BUF_ALIGNMENT);
 const DkShader* pre=ShaderRampa(kRampaExacta|(fxaa?kRampaFxaa:0));
 const DkShader* final=ShaderRampa((fsr_diagnostic==2?0:kRampaExacta)|8|(fsr_diagnostic==0?16:0)|(graduacion_?kRampaGraduacion:0));
 if(fsr_loaded_&&constants&&pre&&final&&
    ensure(fsr_input_image_,ancho,alto,"FSR antialiased input")&&
    fsr_input_image_.ancho==ancho&&fsr_input_image_.alto==alto&&
    (fsr_diagnostic==2||fsr_direct_output||ensure(fsr_easu_image_,ancho_salida,alto_salida,"FSR EASU"))){
  fsr_active_=true;
  auto viewport=[&](unsigned w,unsigned h){
   const DkViewport v={0,0,float(w),float(h),0,1};const DkScissor s={0,0,w,h};
   dkCmdBufSetViewports(cmd,0,&v,1);dkCmdBufSetScissors(cmd,0,&s,1);
  };
  // AA and perceptual game gamma before EASU; the PM4 source already contains HUD.
  std::memcpy(constants.cpu,ubo.cpu,kBytesUboRampa);
  const int32_t pre_rect[4]={0,0,int32_t(ancho),int32_t(alto)};
  const float pre_inverse[4]={1.f/origen.ancho,1.f/origen.alto,1.f/origen.ancho,1.f/origen.alto};
  std::memcpy(constants.cpu+32,pre_rect,sizeof(pre_rect));
  std::memcpy(constants.cpu+48,pre_inverse,sizeof(pre_inverse));
  MarcarGpu(kGpuFsrPre);
  dkCmdBufBarrier(cmd,DkBarrier_Fragments,DkInvalidateFlags_Image);
  auto pre_view=VistaCompleta(fsr_input_image_.imagen);dkCmdBufBindRenderTarget(cmd,&pre_view,nullptr);
  viewport(ancho,alto);
  const DkShader* pre_stages[]={&vs_salida_,pre};dkCmdBufBindShaders(cmd,DkStageFlag_GraphicsMask,pre_stages,2);
  dkCmdBufBindUniformBuffer(cmd,DkStage_Fragment,0,constants.gpu,kBytesUboRampa);
  dkCmdBufBindTexture(cmd,DkStage_Fragment,0,dkMakeTextureHandle(ranura,0));
  dkCmdBufBindTexture(cmd,DkStage_Fragment,1,dkMakeTextureHandle(ranura_tabla,0));
  dkCmdBufDraw(cmd,DkPrimitive_Triangles,3,1,0,0);
  uint32_t input_slot=VistaDe(fsr_input_image_,0x688,0x688);
  auto pass=[&](const DkShader& shader,ImagenDk& target,unsigned offset,unsigned iw,unsigned ih){
   const float values[8]={float(iw),float(ih),float(ancho_salida),float(alto_salida),float(iw),float(ih),0.5f,0};
   std::memcpy(constants.cpu+offset,values,sizeof(values));
   dkCmdBufBarrier(cmd,DkBarrier_Fragments,DkInvalidateFlags_Image);
   const auto target_view=fsr_direct_output?vista:VistaCompleta(target.imagen);dkCmdBufBindRenderTarget(cmd,&target_view,nullptr);
   viewport(ancho_salida,alto_salida);
   const DkShader* stages[]={&vs_salida_,&shader};dkCmdBufBindShaders(cmd,DkStageFlag_GraphicsMask,stages,2);
   dkCmdBufBindUniformBuffer(cmd,DkStage_Fragment,0,constants.gpu+offset,sizeof(values));
   dkCmdBufBindTexture(cmd,DkStage_Fragment,0,dkMakeTextureHandle(input_slot,0));
   dkCmdBufDraw(cmd,DkPrimitive_Triangles,3,1,0,0);
   if(!fsr_direct_output)input_slot=VistaDe(target,0x688,0x688);
  };
  if(fsr_diagnostic!=2){
   MarcarGpu(kGpuFsrEasu);
   pass(fsr_easu_shader_,fsr_easu_image_,DK_UNIFORM_BUF_ALIGNMENT,ancho,alto);
   output_complete=fsr_direct_output;
   // RCAS is applied by the final output shader; no intermediate720p copy.
  }
  MarcarGpu(kGpuFsrOutput);
  if(!output_complete){
   dkCmdBufBarrier(cmd,DkBarrier_Fragments,DkInvalidateFlags_Image);
   dkCmdBufBindRenderTarget(cmd,&vista,nullptr);viewport(ancho_salida,alto_salida);
  }
  ranura=input_slot;fs=final;
  const float output_inverse[4]={1.f/ancho_salida,1.f/alto_salida,fsr_diagnostic==2?1.f/ancho:1.f/ancho_salida,fsr_diagnostic==2?1.f/alto:1.f/alto_salida};
  std::memcpy(ubo.cpu+48,output_inverse,sizeof(output_inverse));
  const uint64_t key=((uint64_t(ancho)<<48)|(uint64_t(alto)<<32)|(uint64_t(ancho_salida)<<16)|alto_salida) ^ (uint64_t(fsr_diagnostic)<<60);
  if(key!=fsr_log_key_){fsr_log_key_=key;REXLOG_INFO("[fsr] ACTIVE input={}x{} output={}x{} AA-before-EASU={} gamma-before-EASU=true; RCAS-in-final={}; HUD included; no source downsample; diagnostic={} (0 full,2 prepass,3 EASU)",ancho,alto,ancho_salida,alto_salida,fxaa,fsr_diagnostic==0,fsr_diagnostic);}
 }
}else if(fsr_log_key_!=0){
 fsr_log_key_=0;REXLOG_INFO("[fsr] BYPASS input={}x{} output={}x{}; native or unsupported scale; no RCAS-only; FXAA={}",ancho,alto,ancho_salida,alto_salida,fxaa);
}
