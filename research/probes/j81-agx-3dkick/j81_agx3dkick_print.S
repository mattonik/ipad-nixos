/*
 * J81 19H394 AGXG4G 3D doorbell, RAM capture (stage 2 for iPadOS, v7). No GPU register is read: runs 12-15 showed R0+0x20 never
 * completes at the first doorbell. Entered by a plain `b` that replaces `mov w9, #0x11` at unslid 0xfffffff006690ff8 (x8 = R0,
 * x19 = lane, x23 = channel, x20/x21/x22 = the doorbell function's x4/x3/x2, x22 = the job stamp).
 *
 * The cave performs the stock doorbell store itself (mov w9,#0x11; str w9,[x8,#0xb00]) AFTER the optional dump and hold, and branches back to the instruction
 * after the original store, so the doorbell is rung exactly once. After the dump (gated path only) it prints "J81R done" and spins J81_HOLD_TICKS
 * counter ticks (default 5 s) so the console stays still for the camera BEFORE the doorbell is rung. Only when the stamp (w22) is in [J81_GATE_LO, J81_GATE_HI] it
 * prints, through IOLog, plain RAM: a header line (lane, channel, block kernel VA, the newest ring entry's three words, x20-x22)
 * and plain dumps of kernel memory the channel object points to (run 23/24 decoded: [x23+0x100] is the kernel VA of the command the ring
 * entry points at, [x23+0x108] the kernel VA of the buffer whose GPU VA is at +0x128): tag 4: the command, [x23+0x100], 16 words; tag 5: the
 * 4 KiB page holding [x23+0x108], 1024 words; tag 6: the next page, 1024 words (the command's record pointer 0xe1c0209050 sits one page
 * after that buffer's GPU VA 0xe1c0208570). All-zero lines are skipped. [x23+0x120] (a GPU VA) is never read. Outside the gate it does the store only. J81_GATE_LO=1 with J81_GATE_HI=0 gives a control that never prints.
 *
 * Frame (0x130): [sp+0x00..0x60) twelve variadic argument slots; [sp+0x60+8*i] saved xi (i=0..17); [sp+0xf0] x29, [sp+0xf8] x30,
 * [sp+0x100] NZCV, [sp+0x108] Ldump's return address, [sp+0x110] address, [sp+0x118] words left, [sp+0x120] tag, [sp+0x128] offset.
 * The branch to IOLog (_j81_print_iolog_b) and the branch back (_j81_print_ret_b) are fixed up by the KPF component.
 */
#ifndef J81_HOLD_STAMP
#define J81_HOLD_STAMP 2
#endif
#ifndef J81_GATE_LO
#define J81_GATE_LO 2
#endif
#ifndef J81_GATE_HI
#define J81_GATE_HI 2
#endif
#ifndef J81_HOLD_TICKS
#ifdef J81_AGX3DKICK_HOSTTEST
#define J81_HOLD_TICKS 0
#else
#define J81_HOLD_TICKS 0x07270E00	/* 5 s at 24 MHz */
#endif
#endif
.text
.p2align 2
.globl _j81_agx3dkick_start, _j81_agx3dkick_entry, _j81_print_iolog_b, _j81_print_ret_b, _j81_agx3dkick_end
_j81_agx3dkick_start:
_j81_agx3dkick_entry:
 sub sp, sp, #0x130
 stp x0, x1, [sp, #0x60]
 stp x2, x3, [sp, #0x70]
 stp x4, x5, [sp, #0x80]
 stp x6, x7, [sp, #0x90]
 stp x8, x9, [sp, #0xa0]
 stp x10, x11, [sp, #0xb0]
 stp x12, x13, [sp, #0xc0]
 stp x14, x15, [sp, #0xd0]
 stp x16, x17, [sp, #0xe0]
 stp x29, x30, [sp, #0xf0]
 mrs x0, nzcv
 str x0, [sp, #0x100]
 cmp w22, #J81_GATE_LO
 b.lo Ldone
 cmp w22, #J81_GATE_HI
 b.hi Ldone
 ldr x6, [x23, #0x120]
 ldr x9, [x19, #0x2d8]
 ldr w9, [x9, #0x10]
 sub w9, w9, #1
 and w9, w9, #0xff
 ldr x10, [x19, #0x2e0]
 mov w11, #20
 madd x10, x9, x11, x10
 ldr w11, [x10]
 ldr w12, [x10, #4]
 ldr w13, [x10, #8]
 str x19, [sp]
 str x23, [sp, #8]
 str x6, [sp, #0x10]
 str x11, [sp, #0x18]
 str x12, [sp, #0x20]
 str x13, [sp, #0x28]
 str x20, [sp, #0x30]
 str x21, [sp, #0x38]
 str x22, [sp, #0x40]
 adr x0, Lfmt_hdr
 bl Lcall
 ldr x0, [x23, #0x100]
 mov x1, #16
 mov x2, #4
 bl Ldump
 cmp w22, #J81_HOLD_STAMP
 b.ne Lnodump
 ldr x0, [x23, #0x108]
 mov x1, #560
 mov x2, #5
 bl Ldump
Lnodump:
 adr x0, Lfmt_done
 bl Lcall
 cmp w22, #J81_HOLD_STAMP
 b.ne Ldone
 mrs x0, cntpct_el0
 movz x1, #(J81_HOLD_TICKS & 0xffff)
 movk x1, #(J81_HOLD_TICKS >> 16), lsl #16
 add x1, x0, x1
Lhold:
 mrs x0, cntpct_el0
 cmp x0, x1
 b.lo Lhold
Ldone:
 ldr x8, [sp, #0xa0]
 mov w9, #0x11
 str w9, [x8, #0xb00]
 ldr x0, [sp, #0x100]
 msr nzcv, x0
 ldp x0, x1, [sp, #0x60]
 ldp x2, x3, [sp, #0x70]
 ldp x4, x5, [sp, #0x80]
 ldp x6, x7, [sp, #0x90]
 ldp x8, x9, [sp, #0xa0]
 ldp x10, x11, [sp, #0xb0]
 ldp x12, x13, [sp, #0xc0]
 ldp x14, x15, [sp, #0xd0]
 ldp x16, x17, [sp, #0xe0]
 ldp x29, x30, [sp, #0xf0]
 add sp, sp, #0x130
 mov w9, #0x11
_j81_print_ret_b:
#ifdef J81_AGX3DKICK_HOSTTEST
 b _test_ret
#else
 b _j81_print_ret_b
#endif
/* Ldump: x0 = address, x1 = word count (multiple of 8), x2 = tag. Prints "J81R <tag:offset> w0..w7" per eight words; an all-zero line is skipped (its offset is simply absent). */
Ldump:
 str x30, [sp, #0x108]
 str x0, [sp, #0x110]
 str x1, [sp, #0x118]
 str x2, [sp, #0x120]
 str xzr, [sp, #0x128]
Ldump_loop:
 ldr x1, [sp, #0x118]
 cbz x1, Ldump_end
 ldr x0, [sp, #0x110]
 ldr x2, [sp, #0x120]
 ldr x3, [sp, #0x128]
 orr x2, x3, x2, lsl #16
 str x2, [sp]
 ldp w4, w5, [x0]
 ldp w6, w7, [x0, #8]
 ldp w8, w9, [x0, #16]
 ldp w10, w11, [x0, #24]
 orr w12, w4, w5
 orr w12, w12, w6
 orr w12, w12, w7
 orr w12, w12, w8
 orr w12, w12, w9
 orr w12, w12, w10
 orr w12, w12, w11
 cbz w12, Ldump_next
 stp x4, x5, [sp, #8]
 stp x6, x7, [sp, #0x18]
 stp x8, x9, [sp, #0x28]
 stp x10, x11, [sp, #0x38]
 adr x0, Lfmt_d
 bl Lcall
Ldump_next:
 ldr x0, [sp, #0x110]
 add x0, x0, #32
 str x0, [sp, #0x110]
 ldr x1, [sp, #0x118]
 sub x1, x1, #8
 str x1, [sp, #0x118]
 ldr x3, [sp, #0x128]
 add x3, x3, #8
 str x3, [sp, #0x128]
 b Ldump_loop
Ldump_end:
 ldr x30, [sp, #0x108]
 ret
Lcall:
_j81_print_iolog_b:
#ifdef J81_AGX3DKICK_HOSTTEST
 b _host_iolog
#else
 b _j81_print_iolog_b
#endif
Lfmt_hdr:
 .asciz "J81R hdr lane=%lx chan=%lx blk=%lx e=%x,%x,%x a=%lx b=%lx c=%lx\n"
Lfmt_done:
 .asciz "J81R done\n"
Lfmt_d:
 .asciz "J81R %05x %x %x %x %x %x %x %x %x\n"
.p2align 2
_j81_agx3dkick_end:
