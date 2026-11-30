/* Host glue for the capture cave (macOS arm64). test_call(r0, lane, channel, stamp) loads sentinels into x0-x7 and x9-x17, x29 and x30,
 * sets NZCV, x8 = r0 and enters the cave. _host_iolog stands in for IOLog: it logs the format pointer and the six
 * stack argument slots and returns. _test_ret stands in for the instruction after the patch site: it records the
 * registers, NZCV and sp as the cave left them, and returns to test_call's caller. */
.text
.p2align 2
.globl _test_call, _test_ret, _host_iolog
_test_call:
 stp x29, x30, [sp, #-16]!
 stp x19, x20, [sp, #-16]!
 stp x21, x22, [sp, #-16]!
 stp x23, x24, [sp, #-16]!
 stp x25, x26, [sp, #-16]!
 stp x27, x28, [sp, #-16]!
 mov x8, x0
 mov x19, x1
 mov x23, x2
 mov x22, x3
 adrp x1, _test_entry_sp@PAGE
 mov x2, sp
 str x2, [x1, _test_entry_sp@PAGEOFF]
 adrp x1, _test_saved_sp@PAGE
 str x2, [x1, _test_saved_sp@PAGEOFF]
 movz x20, #3
 movz x21, #1
 movz x0, #0xa000
 movz x1, #0xa001
 movz x2, #0xa002
 movz x3, #0xa003
 movz x4, #0xa004
 movz x5, #0xa005
 movz x6, #0xa006
 movz x7, #0xa007
 movz x9, #0xa009
 movz x10, #0xa010
 movz x11, #0xa011
 movz x12, #0xa012
 movz x13, #0xa013
 movz x14, #0xa014
 movz x15, #0xa015
 movz x16, #0xa016
 movz x17, #0xa017
 movz x29, #0xa029
 movz x30, #0xa030
 mov x0, #0
 movk x0, #0xa000, lsl #16
 msr nzcv, x0
 movz x0, #0xa000
 b _j81_agx3dkick_entry
_test_ret:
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
 stp x29, x30, [x24, #0x90]
 mrs x1, nzcv
 str x1, [x24, #0xa0]
 mov x1, sp
 str x1, [x24, #0xa8]
 adrp x1, _test_saved_sp@PAGE
 ldr x1, [x1, _test_saved_sp@PAGEOFF]
 mov sp, x1
 ldp x27, x28, [sp], #16
 ldp x25, x26, [sp], #16
 ldp x23, x24, [sp], #16
 ldp x21, x22, [sp], #16
 ldp x19, x20, [sp], #16
 ldp x29, x30, [sp], #16
 ret
_host_iolog:
 adrp x9, _iolog_n@PAGE
 ldr w10, [x9, _iolog_n@PAGEOFF]
 add w11, w10, #1
 str w11, [x9, _iolog_n@PAGEOFF]
 adrp x9, _iolog_log@PAGE
 add x9, x9, _iolog_log@PAGEOFF
 mov x11, #104
 madd x9, x10, x11, x9
 str x0, [x9]
 ldp x10, x11, [sp]
 stp x10, x11, [x9, #8]
 ldp x10, x11, [sp, #0x10]
 stp x10, x11, [x9, #24]
 ldp x10, x11, [sp, #0x20]
 stp x10, x11, [x9, #40]
 ldp x10, x11, [sp, #0x30]
 stp x10, x11, [x9, #56]
 ldp x10, x11, [sp, #0x40]
 stp x10, x11, [x9, #72]
 ldp x10, x11, [sp, #0x50]
 stp x10, x11, [x9, #88]
 ret
