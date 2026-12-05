// Horizon AArch64 exception ABI: x0=description, x1=ThreadExceptionFrameA64*.
// Registers x0..x8/LR/SP/PC/PSTATE are restored by svcReturnFromException;
// the remaining general and SIMD registers are saved/restored here.
.section .text.__libnx_exception_entry, "ax", %progbits
.global __libnx_exception_entry
.type __libnx_exception_entry, %function
.align 2
__libnx_exception_entry:
    cbz x1, .Lfatal
    adrp x2, ufc3_exception_state
    add x2, x2, :lo12:ufc3_exception_state
    str x1, [x2]
    str w0, [x2, #8]
    str wzr, [x2, #12]
    stp x9, x10, [x2, #88]
    stp x11, x12, [x2, #104]
    stp x13, x14, [x2, #120]
    stp x15, x16, [x2, #136]
    stp x17, x18, [x2, #152]
    stp x19, x20, [x2, #168]
    stp x21, x22, [x2, #184]
    stp x23, x24, [x2, #200]
    stp x25, x26, [x2, #216]
    stp x27, x28, [x2, #232]
    str x29, [x2, #248]
    mrs x3, fpsr
    str w3, [x2, #288]
    mrs x3, fpcr
    str w3, [x2, #292]
    stp q0, q1, [x2, #304]
    stp q2, q3, [x2, #336]
    stp q4, q5, [x2, #368]
    stp q6, q7, [x2, #400]
    stp q8, q9, [x2, #432]
    stp q10, q11, [x2, #464]
    stp q12, q13, [x2, #496]
    stp q14, q15, [x2, #528]
    stp q16, q17, [x2, #560]
    stp q18, q19, [x2, #592]
    stp q20, q21, [x2, #624]
    stp q22, q23, [x2, #656]
    stp q24, q25, [x2, #688]
    stp q26, q27, [x2, #720]
    stp q28, q29, [x2, #752]
    stp q30, q31, [x2, #784]
    adrp x3, ufc3_exception_stack
    add x3, x3, :lo12:ufc3_exception_stack
    add x3, x3, #16, lsl #12
    mov sp, x3
    mov x0, x2
    bl ufc3_dispatch_exception
    cbz w0, .Lfatal
    adrp x8, ufc3_exception_state
    add x8, x8, :lo12:ufc3_exception_state
    ldr w2, [x8, #288]
    msr fpsr, x2
    ldr w2, [x8, #292]
    msr fpcr, x2
    ldp q0, q1, [x8, #304]
    ldp q2, q3, [x8, #336]
    ldp q4, q5, [x8, #368]
    ldp q6, q7, [x8, #400]
    ldp q8, q9, [x8, #432]
    ldp q10, q11, [x8, #464]
    ldp q12, q13, [x8, #496]
    ldp q14, q15, [x8, #528]
    ldp q16, q17, [x8, #560]
    ldp q18, q19, [x8, #592]
    ldp q20, q21, [x8, #624]
    ldp q22, q23, [x8, #656]
    ldp q24, q25, [x8, #688]
    ldp q26, q27, [x8, #720]
    ldp q28, q29, [x8, #752]
    ldp q30, q31, [x8, #784]
    ldp x9, x10, [x8, #88]
    ldp x11, x12, [x8, #104]
    ldp x13, x14, [x8, #120]
    ldp x15, x16, [x8, #136]
    ldp x17, x18, [x8, #152]
    ldp x19, x20, [x8, #168]
    ldp x21, x22, [x8, #184]
    ldp x23, x24, [x8, #200]
    ldp x25, x26, [x8, #216]
    ldp x27, x28, [x8, #232]
    ldr x29, [x8, #248]
    mov w0, wzr
    // A far branch to the libnx wrapper acquires an x16-clobbering linker
    // veneer once the original game makes .text exceed A64 branch range.
    // All interrupted registers are restored now: issue the SVC in place.
    svc #0x28
    b .Lreturn_failed
.Lfatal:
    mov w0, #0xf801
    svc #0x28
.Lreturn_failed:
    b .Lreturn_failed // ReturnFromException must not return here.
.size __libnx_exception_entry, .-__libnx_exception_entry

.section .text.ufc3_exception_probe_store, "ax", %progbits
.global ufc3_exception_probe_store
.type ufc3_exception_probe_store, %function
.align 2
ufc3_exception_probe_store:
    stp x28, x30, [sp, #-16]!
    mov x9, #0x1234
    mov x16, #0x5678
    mov x28, #0x9abc
    mrs x10, fpcr
    mrs x11, fpsr
    movi v0.16b, #0x5a
    movi v31.16b, #0xa5
    str w1, [x0]
    mov w0, wzr
    mov x2, #0x1234
    cmp x9, x2
    cset w3, ne
    orr w0, w0, w3
    mov x2, #0x5678
    cmp x16, x2
    cset w3, ne
    orr w0, w0, w3, lsl #1
    mov x2, #0x9abc
    cmp x28, x2
    cset w3, ne
    orr w0, w0, w3, lsl #2
    mrs x2, fpcr
    cmp x2, x10
    cset w3, ne
    orr w0, w0, w3, lsl #3
    mrs x2, fpsr
    cmp x2, x11
    cset w3, ne
    orr w0, w0, w3, lsl #4
    umov w2, v0.b[0]
    cmp w2, #0x5a
    cset w3, ne
    orr w0, w0, w3, lsl #5
    umov w2, v31.b[0]
    cmp w2, #0xa5
    cset w3, ne
    orr w0, w0, w3, lsl #6
    ldp x28, x30, [sp], #16
    ret
.size ufc3_exception_probe_store, .-ufc3_exception_probe_store
