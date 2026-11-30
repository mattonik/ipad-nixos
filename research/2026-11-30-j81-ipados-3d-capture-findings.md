# iPadOS 15.8.5 (19H394) 3D doorbell: what the in-kernel capture got (2026-11-30)

Method: a KPF patch (palera1n `--override-kpf`) replaces `mov w9,#0x11` at unslid
`0xfffffff006690ff8` (kernel slide 0xc200000 / 0xda00000 per boot) in AGXG4G,
the instruction before the 3D MTS doorbell store `str w9,[x8,#0xb00]`; the cave
prints plain RAM through the kernel's `IOLog` to the verbose console
(`-V`), photographed from the iPad screen, then performs the doorbell store itself
and returns after it. Source and tests: `research/probes/j81-agx-3dkick/`. All values below
were read from phone photos (enlarged crops); a few digits marked (?) are uncertain.
No GPU register was read (the first read at the doorbell never completed on every
attempt, but the platform also restarts by itself, so that is not proven to be a
hang of the GPU block).

## At the doorbell
- x0 lane, x1 channel, x2 job stamp, x3 = b, x4 = a. First stamp-2 doorbell on three
  boots: (a=3,b=1), (a=0,b=3), (a=3,b=1). Stamp is the same, a and b differ.
- Newest ring entry (index producer-1): `{1, W1, stamp}` with W1 = 0x43200080
  (run 23), 0x43200180 (run 24), 0x43200000 (run 26). W1 = the GPU VA of the
  buffer at channel +0x120 with bit 31 cleared (0xe1c3200080 -> 0x43200080).
- Channel +0x120 holds a 40-bit GPU VA (0xe1c3200080 etc.), NOT a kernel pointer.

## Channel object (x23), run 23 words, little-endian pairs `lo hi` = one u64
```
+0x000 19b2f070 fffffff0 | 1 0 | 034e0640 fffffff8 | d0b10000 fffffff5
+0x020 1 0 9 0 0 0 0 0
+0x040 0 0 0 0 0 0 0 0
+0x060 0 0 0 0 2 0 | cfc87000 fffffff5
+0x080 cfc87000 fffffff5 | 24 90 1440 0 | cfc87000 fffffff5
+0x0a0 cfc88440 fffffff5 | 0 0 0 0 0 0
+0x0c0 0 0 0 0 0 0 0 0
+0x0e0 0 0 0 0 1 1 24 144
+0x100 ca260080 fffffff9 | ca264570 fffffff9 | ca2645d0 fffffff9 | 2 0   (+0x118 = 2 = last stamp)
+0x120 c3200080 e1 | c0208570 e1 | c02085d0 e1 | c0200000 e1
+0x140 0 0 | d015e080 fffffff5 | 0 1 | 0 0
+0x160 9dafc558 fffffff7 | 9d6f3b80 fffffff7 | 1 1 1 1
```
Kernel buffers at +0x100/+0x108/+0x110 correspond to the GPU VAs at +0x120/+0x128/+0x130
(same low 12 bits).

## Lane object (x19)
```
+0x140 ffffffff 0 0 0 0 0 0 2
+0x160 b6a4c190 fffffff6 | 580 0 | 8c0 0 | 600 0         (+0x160 Fender object; size fields 0x580, 0x8c0, 0x600)
+0x180 2c0 0 | 40 0 | 0 0 | 40 0
+0x1a0 40 0 | d0b10000 fffffff5 (RGX object) | 9d004000 fffffff7 | 0 0
+0x2c0 ca3beec0 fffffff9 | c025adc0 e1 | c025aec0 e1 | ca3bee00 fffffff9 (ring control)
+0x2e0 ca3c02c0 fffffff9 (ring entries) | c025ae00 e1 | c025c2c0 e1 | ca3bee40 fffffff9
```

## The command at [x23+0x100] (kernel buffer, 16 words dumped, the rest of the 0x8c0 range is zero)
Run 24: `c0209050 c0209090 c020000c 0 0 24 ffffffff 1 | 0 1 0 43335e80 0 0 1 0`
Run 26: `c0208570 c02085d0 c0200000 3 0 24 ffffffff 1 | 0 1 0 43333e00(?) 0 0 1 0`
In run 26 the first three words are the GPU VAs of channel +0x128/+0x130/+0x138.
The buffers they point to (B at [x23+0x108], 0x60 bytes) are almost empty:
`+0x10: 0 0 0 0 144 0 0 0`, `+0x580: 2 0 0 0 2 0 0 0`, `+0x5c0: 144 0 0 0 432bc000 43234000 0 0`
(432bc000 and 43234000 look like firmware-side VAs). The next page is mapped and all zero.

## What this is, and is not
- The first stamp-2 doorbell is a small/initial job, not a frame render. No real 3D
  frame job was captured: the palera1n boot of this iPad restarts by itself about
  30 s after "Booting Kernel" (with or without `-V`, with or without the probe patch),
  usually before or soon after the first doorbell.
- Open: what the command's fields (3, 0x24, 0xffffffff, 1, the 0x43...e80 word) mean,
  what the lane size table (0x580, 0x8c0, 0x600, 0x2c0, 0x40 x 4) is the table of.
