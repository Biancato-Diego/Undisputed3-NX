// SDK 0.10 ArgTranslator reads every register argument through u32. These two
// APIs carry a 64-bit byte count in a single GPR; preserve all of r6/r10 while
// retaining the SDK translator for 32-bit arguments and guest pointers.
REX_HOOK_RAW(__imp__XamShowDeviceSelectorUI) {
    using A=rex::ppc::ArgTranslator;
    ctx.r3.u64=rex::kernel::xam::XamShowDeviceSelectorUI_entry(
        ctx.r3.u32,ctx.r4.u32,ctx.r5.u32,ctx.r6.u64,
        A::GetValue<mapped_u32>(ctx,base,4),A::GetValue<mapped_void>(ctx,base,5));
}
REX_HOOK_RAW(__imp__XamContentCreateEx) {
    using A=rex::ppc::ArgTranslator;
    ctx.r3.u64=rex::kernel::xam::XamContentCreateEx_entry(
        ctx.r3.u32,A::GetValue<mapped_string>(ctx,base,1),
        A::GetValue<mapped_void>(ctx,base,2),ctx.r6.u32,
        A::GetValue<mapped_u32>(ctx,base,4),A::GetValue<mapped_u32>(ctx,base,5),
        ctx.r9.u32,ctx.r10.u64,A::GetValue<mapped_void>(ctx,base,8));
}
