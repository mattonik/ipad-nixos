#!/usr/bin/env python3
"""Resize a 32x32 .gfx (the g5i triangle) to a 256x256 render target (request 91 roadmap a1, 2026-12-02). Up to 512 px the macrotile grid (4x4 macrotiles of 4x4 tiles), ISP_RGN 0x14, 0xf18 = 0x00040004, the region headers (1280 B) and the TPC (2 KiB) do not change.
usage: j81_gfx_resize.py IN.gfx OUT.gfx NAME [SIZE=256] [--rgb]      (--rgb: swap the clear colour's R and B so that the target's raw bytes (R, G, B, A) read as the display's B, G, R, X: red stays red on /dev/fb0)
Edits: rt_w/rt_h; tiles; TA block W+0x3ac (tiling: (h-1) << 16 | (w-1)) and W+0x3b0 ((ty-1) << 12 | (tx-1)); the VDM/PPP page: TERMINATE0 (+0x804: clip_right << 18 | clip_top << 9 | clip_bottom, tile units, inclusive; +0x100 is the PPP varying-state header 0x001c0000 and is NOT touched: the first version of this tool wrote TERMINATE0 there, which corrupted the state block and hung every resized TA, request 96), REGION_CLIP0/1 (+0x174/+0x178: low bits = tx-1 / ty-1), the four viewport words (+0x17c..+0x188: size/2 as f32).
The 3D record's scale words are recomputed by the builder from rt_w/rt_h; build the blob with J81_RT_LINEAR=1 and set blob flag bit 27 (0x8000000) for the 256 KiB target."""
import struct, sys

src, dst, name = sys.argv[1:4]
size = int(sys.argv[4]) if len(sys.argv) > 4 and sys.argv[4].isdigit() else 256
rgb = "--rgb" in sys.argv
assert size % 32 == 0 and 32 <= size <= 512, "up to 512 px keeps the 4x4 macrotile grid"
tx = ty = size // 32
f32 = lambda v: struct.unpack("<I", struct.pack("<f", v))[0]
res = []
for l in open(src).read().splitlines():
    k = l.split(" ", 1)[0]
    if k == "name":
        l = f"name {name}"
    elif k == "change":
        l = f"change {size}x{size} render target (j81_gfx_resize.py)"
    elif k == "rt_w" or k == "rt_h":
        l = f"{k} {size}"
    elif k == "rt_layout":
        l = "rt_layout linear"
    elif k == "tiles":
        l = f"tiles {tx} {ty}"
    elif k == "clear_rgba_f32" and rgb:
        r, g, b, a = l.split(" ", 1)[1].split()
        l = f"clear_rgba_f32 {b} {g} {r} {a}"
    elif k == "ta_block32_at_W+0x3a4":
        t = l.split(" ", 1)[1].split()
        t[2] = f"{(size - 1) << 16 | (size - 1):08x}"          # W+0x3ac
        t[3] = f"{(ty - 1) << 12 | (tx - 1):08x}"              # W+0x3b0
        l = k + " " + " ".join(t)
    elif k == "vdm_hex":
        b = bytearray(bytes.fromhex(l.split(" ", 1)[1]))
        assert struct.unpack_from("<I", b, 0x100)[0] == 0x001c0000 and struct.unpack_from("<I", b, 0x17c)[0] == f32(16.0), "not the g5i PPP page"
        assert struct.unpack_from("<I", b, 0x800)[0] == 0x02000000 and struct.unpack_from("<I", b, 0x804)[0] == 0, "no pres_terminate header at +0x800"
        struct.pack_into("<I", b, 0x804, (tx - 1) << 18 | (ty - 1))                                  # TERMINATE0 (+0x100 = varying header, left alone)
        struct.pack_into("<I", b, 0x174, 0x80000000 | (tx - 1))                                      # REGION_CLIP0
        struct.pack_into("<I", b, 0x178, ty - 1)                                                     # REGION_CLIP1
        for o in (0x17c, 0x180, 0x184, 0x188):
            struct.pack_into("<I", b, o, f32(size / 2.0))                                            # viewport
        l = "vdm_hex " + b.hex()
    elif k == "prog_hex" and rgb:
        b = bytearray(bytes.fromhex(l.split(" ", 1)[1]))
        pat = struct.pack("<4f", 1.0, 0.0, 0.0, 1.0)
        i = bytes(b).find(pat)
        assert i >= 0, "clear colour floats not found in the programs page"
        b[i:i + 16] = struct.pack("<4f", 0.0, 0.0, 1.0, 1.0)
        l = "prog_hex " + b.hex()
    res.append(l)
open(dst, "w").write("\n".join(res) + "\n")
open(dst + ".expect", "w").write(open(src + ".expect").read())
print(name, size, "rgb" if rgb else "")
