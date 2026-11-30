/*
 * J81 19H394 AGXG4G 3D doorbell snapshot, printing variant (stage 1b). Replaces the planned-fault cave: this one does
 * not panic, it prints the six RGX registers through the kernel's own IOLog and then carries on with the doorbell.
 *
 * Entered by a plain `b` that replaces `mov w9, #0x11` at unslid 0xfffffff006690ff8 (x8 = R0, the RGX register base).
 * (v5: the cave performs the displaced doorbell store itself (mov w9,#0x11; str w9,[x8,#0xb00]) FIRST, because run 14 showed even the
 * core-ID read (+0x20) never completes before the store, then prints and reads, and branches back to the instruction AFTER the
 * original store: the doorbell is rung exactly once. v4: reads in the order +0x20, +0x130, +0x3c8, +0x8, +0xc, +0x4, +0x0, each as "J81R rd N +off" before and "J81R = value" after,
 * because run 13 showed the first read (+0x0) never completes. v3: after the entry marker it also prints R0 and the result of an AT S1E1R translation of it, PAR_EL1, which tells
 * whether R0 is mapped without touching it.) It saves x0-x17, x29, x30 and NZCV on the stack, then for each register: prints "J81R pre N" (so that the last line
 * on the verbose console names a read that hung the bus), reads it with a plain 32-bit load into a stack slot. After
 * the six reads it prints them in one line, restores everything, executes the displaced `mov w9, #0x11` and branches
 * back to the instruction after the patch site. The branch to IOLog (_j81_print_iolog_b) and the branch back
 * (_j81_print_ret_b) are fixed up by the KPF component when it emits the cave; in the host build they are real branches
 * to the harness. Only loads from the RGX page: no MMIO or memory store except the cave's own stack frame.
 *
 * Frame (0x110): [sp+0x00..0x30) six variadic argument slots (Apple arm64 passes variadic arguments on the stack);
 * [sp+0x30+8*i] saved xi (i = 0..17); [sp+0xc0] x29, [sp+0xc8] x30, [sp+0xd0] NZCV; [sp+0xe0+8*k] the six values.
 */
.macro READ idx, off
 mov x9, #\idx
 str x9, [sp]
 mov x9, #\off
 str x9, [sp, #8]
 adr x0, Lfmt_rd
 bl Lcall
 ldr x8, [sp, #0x70]
 ldr w9, [x8, #\off]
 str x9, [sp]
 adr x0, Lfmt_val
 bl Lcall
.endmacro
.text
.p2align 2
.globl _j81_agx3dkick_start, _j81_agx3dkick_entry, _j81_print_iolog_b, _j81_print_ret_b, _j81_agx3dkick_end
_j81_agx3dkick_start:
_j81_agx3dkick_entry:
 sub sp, sp, #0x110
 stp x0, x1, [sp, #0x30]
 stp x2, x3, [sp, #0x40]
 stp x4, x5, [sp, #0x50]
 stp x6, x7, [sp, #0x60]
 stp x8, x9, [sp, #0x70]
 stp x10, x11, [sp, #0x80]
 stp x12, x13, [sp, #0x90]
 stp x14, x15, [sp, #0xa0]
 stp x16, x17, [sp, #0xb0]
 stp x29, x30, [sp, #0xc0]
 mrs x0, nzcv
 str x0, [sp, #0xd0]
 mov x9, #0
 str x9, [sp]
 adr x0, Lfmt_pre
 bl Lcall
 ldr x8, [sp, #0x70]
 mov w9, #0x11
 str w9, [x8, #0xb00]
 adr x0, Lfmt_kick
 bl Lcall
 ldr x8, [sp, #0x70]
 str x8, [sp]
#ifdef J81_AGX3DKICK_HOSTTEST
 mov x9, #0xfeed
#else
 at s1e1r, x8
 isb
 mrs x9, par_el1
#endif
 str x9, [sp, #8]
 adr x0, Lfmt_par
 bl Lcall
 READ 1, 0x20
 READ 2, 0x130
 READ 3, 0x3c8
 READ 4, 0x8
 READ 5, 0xc
 READ 6, 0x4
 READ 7, 0x0
 ldr x0, [sp, #0xd0]
 msr nzcv, x0
 ldp x0, x1, [sp, #0x30]
 ldp x2, x3, [sp, #0x40]
 ldp x4, x5, [sp, #0x50]
 ldp x6, x7, [sp, #0x60]
 ldp x8, x9, [sp, #0x70]
 ldp x10, x11, [sp, #0x80]
 ldp x12, x13, [sp, #0x90]
 ldp x14, x15, [sp, #0xa0]
 ldp x16, x17, [sp, #0xb0]
 ldp x29, x30, [sp, #0xc0]
 add sp, sp, #0x110
 mov w9, #0x11
_j81_print_ret_b:
#ifdef J81_AGX3DKICK_HOSTTEST
 b _test_ret
#else
 b _j81_print_ret_b
#endif
Lcall:
_j81_print_iolog_b:
#ifdef J81_AGX3DKICK_HOSTTEST
 b _host_iolog
#else
 b _j81_print_iolog_b
#endif
Lfmt_pre:
 .asciz "J81R pre %u\n"
Lfmt_kick:
 .asciz "J81R kicked\n"
Lfmt_par:
 .asciz "J81R r0 %lx par %lx\n"
Lfmt_rd:
 .asciz "J81R rd %u +%x\n"
Lfmt_val:
 .asciz "J81R = %x\n"
.p2align 2
_j81_agx3dkick_end:
