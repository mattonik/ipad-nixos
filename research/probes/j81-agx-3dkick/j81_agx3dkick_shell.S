/*
 * J81 19H394 AGXG4G 3D doorbell snapshot (stage 1). Planned panic, no return.
 *
 * Entered by a plain `b` that replaces `mov w9, #0x11` at unslid 0xfffffff006690ff8, the instruction before the
 * 3D MTS store `str w9, [x8, #0xb00]` (vtable slot 0x148 of the lane class at 0xfffffff006f2de28). At that point:
 *   x8  = R0, the RGX register base ([[x19 + 0x1a8] + 0xd10], loaded by the instruction before the patch);
 *   x19 = the lane object (ring control [x19 + 0x2d8], 20-byte ring entries [x19 + 0x2e0]);
 *   x23 = the channel object passed as x1 (its firmware block, kernel VA, at [x23 + 0x120]);
 *   x20, x21, x22 = the doorbell function's x4, x3, x2 (x2 = the job's stamp value).
 * x19-x23, x29, x30, sp and x18 are left untouched so the panic report shows them as the kext had them.
 *
 * Register layout at the fault (decode_panic.py):
 *   x0  CLK_CTRL low (R0 + 0x0000)      x1  CLK_CTRL high (R0 + 0x0004)
 *   x2  CLK_STATUS low (R0 + 0x0008)    x3  CLK_STATUS high (R0 + 0x000c)
 *   x4  SIDEKICK_IDLE (R0 + 0x03c8)     x5  EVENT_STATUS (R0 + 0x0130)
 *   x6  channel block kernel VA         x7  ring entry word 1 (the block's firmware VA)
 *   x8  R0 (unchanged)                  x9  ring entry index
 *   x10 ring entry word 0 (expected 1)  x11 ring entry word 2 (expected = x22)
 *   x12 block +0x140   x13 block +0x200   x14 block +0x204   x15 block +0x208   x16 block +0x20c
 *   x17 marker 0x3d00 = far             pc  _j81_agx3dkick_fault
 * The six register reads come first, so a fault in a later pointer read still leaves them in the report (then far is
 * that pointer, not 0x3d00). If 0x3d00 were readable, `brk #0x3d00` panics instead. Only loads: no MMIO or memory store anywhere in the device path.
 */
.text
.p2align 2
.globl _j81_agx3dkick_start, _j81_agx3dkick_entry, _j81_agx3dkick_fault, _j81_agx3dkick_end
_j81_agx3dkick_start:
_j81_agx3dkick_entry:
 ldr w0, [x8]
 ldr w1, [x8, #0x4]
 ldr w2, [x8, #0x8]
 ldr w3, [x8, #0xc]
 ldr w4, [x8, #0x3c8]
 ldr w5, [x8, #0x130]
 ldr x6, [x23, #0x120]
 ldr x9, [x19, #0x2d8]
 ldr w9, [x9, #0x10]
 sub w9, w9, #1
 and w9, w9, #0xff
 ldr x10, [x19, #0x2e0]
 mov w11, #20
 madd x10, x9, x11, x10
 ldr w7, [x10, #0x4]
 ldr w11, [x10, #0x8]
 ldr w10, [x10]
 mov x12, #0
 mov x13, #0
 mov x14, #0
 mov x15, #0
 mov x16, #0
 cbz x6, Lno_block
 ldr w12, [x6, #0x140]
 ldr w13, [x6, #0x200]
 ldr w14, [x6, #0x204]
 ldr w15, [x6, #0x208]
 ldr w16, [x6, #0x20c]
Lno_block:
 mov x17, #0x3d00
_j81_agx3dkick_fault:
#ifdef J81_AGX3DKICK_HOSTTEST
 b _test_capture
#else
 ldr wzr, [x17]
 brk #0x3d00
#endif
_j81_agx3dkick_end:
