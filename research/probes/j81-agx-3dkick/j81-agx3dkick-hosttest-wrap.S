/* Host harness glue (macOS arm64 only): test_call(r0, lane, channel) enters the cave the way the patched kext does
 * (x8 = R0, x19 = lane, x23 = channel, x20-x22 = sentinels) and _test_capture, which the host build branches to in
 * place of the fault, records x0-x23 and returns to test_call's caller. */
.text
.p2align 2
.globl _test_call, _test_capture
_test_call:
 stp x29, x30, [sp, #-16]!
 stp x19, x20, [sp, #-16]!
 stp x21, x22, [sp, #-16]!
 stp x23, x24, [sp, #-16]!
 mov x8, x0
 mov x19, x1
 mov x23, x2
 mov x20, #0x2020
 mov x21, #0x2121
 mov x22, #0x2222
 mov x0, #0
 mov x1, #0
 mov x2, #0
 b _j81_agx3dkick_entry
_test_capture:
 adrp x24, _test_regs@PAGE
 add x24, x24, _test_regs@PAGEOFF
 stp x0, x1, [x24, #0x00]
 stp x2, x3, [x24, #0x10]
 stp x4, x5, [x24, #0x20]
 stp x6, x7, [x24, #0x30]
 stp x8, x9, [x24, #0x40]
 stp x10, x11, [x24, #0x50]
 stp x12, x13, [x24, #0x60]
 stp x14, x15, [x24, #0x70]
 stp x16, x17, [x24, #0x80]
 str xzr, [x24, #0x90]
 stp x19, x20, [x24, #0x98]
 stp x21, x22, [x24, #0xa8]
 str x23, [x24, #0xb8]
 ldp x23, x24, [sp], #16
 ldp x21, x22, [sp], #16
 ldp x19, x20, [sp], #16
 ldp x29, x30, [sp], #16
 ret
