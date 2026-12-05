bool VerifyNativeScaler(PPCContext& ctx,uint8_t* base){
 auto* memory=rex::Runtime::instance()->memory();const PPCContext saved=ctx;
 const uint32_t scratch=memory->SystemHeapAlloc(1024,32);if(!scratch)return false;
 auto* words=memory->TranslateVirtual<rex::be<uint32_t>*>(scratch);
 for(unsigned i=0;i<256;++i)words[i]=0xA55AA55A;
 // The worker starts with r1 at the stack's upper boundary. PPC stack
 // arguments live above the callee's r1, so reserve a real caller frame first.
 if(saved.r1.u64>0xffffffffull||saved.r1.u32<256u||(saved.r1.u32&15u)){
  memory->SystemHeapFree(scratch);return false;
 }
 const uint32_t call_sp=saved.r1.u32-256u;
 auto* heap=memory->LookupHeap(call_sp);
 if(!heap||memory->LookupHeap(call_sp+255u)!=heap||
    heap->QueryRangeAccess(call_sp,call_sp+255u)!=rex::memory::PageAccess::kReadWrite){
  memory->SystemHeapFree(scratch);REXLOG_ERROR("Scaler preflight caller frame is not fully writable: {:08X}",call_sp);return false;
 }
 const uint32_t previous_backchain=*memory->TranslateVirtual<rex::be<uint32_t>*>(call_sp);
 *memory->TranslateVirtual<rex::be<uint32_t>*>(call_sp)=saved.r1.u32;
 ctx.r1.u64=call_sp;
 constexpr unsigned offsets[]={84,92,100,108};uint32_t previous[4];
 for(unsigned i=0;i<4;++i){auto* slot=memory->TranslateVirtual<rex::be<uint32_t>*>(call_sp+offsets[i]);previous[i]=*slot;*slot=0;}
 *memory->TranslateVirtual<rex::be<uint32_t>*>(ctx.r1.u32+100)=scratch+16;
 *memory->TranslateVirtual<rex::be<uint32_t>*>(ctx.r1.u32+108)=200;
 const uint32_t target=ufc3::gpu::scaler::Size(ufc3::gpu::video::Width(),ufc3::gpu::video::Height());
 ctx.r3.u32=0;ctx.r4.u32=ufc3::gpu::scaler::Size(1280,720);
 ctx.r5.u32=0;ctx.r6.u32=target;ctx.r7.u32=ctx.r4.u32;
 ctx.r8.u32=7;ctx.r9.u32=0;ctx.r10.u32=7;
 InvokeTitleImport("VdInitializeScalerCommandBuffer",ctx,base);
 bool okay=ctx.r3.u32==200&&ctx.r1.u64==call_sp&&ctx.r13.u64==saved.r13.u64;
 for(unsigned i=0;i<200;++i)okay=uint32_t(words[4+i])==0x80000000u&&okay;
 okay=uint32_t(words[3])==0xA55AA55A&&uint32_t(words[204])==0xA55AA55A&&okay;
 for(unsigned i=0;i<4;++i)*memory->TranslateVirtual<rex::be<uint32_t>*>(call_sp+offsets[i])=previous[i];
 *memory->TranslateVirtual<rex::be<uint32_t>*>(call_sp)=previous_backchain;
 memory->SystemHeapFree(scratch);ctx=saved;
 REXLOG_INFO("Native fullscreen scaler / title12-argument PPC ABI /720p to selected display /200 legal NOPs / output canaries: {}",okay?"PASS":"FAIL");
 return okay;
}
