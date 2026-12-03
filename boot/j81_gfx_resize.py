#!/usr/bin/env python3
"""Resize a 32x32 .gfx (the g5i triangle) to a 256x256 render target (request 91 roadmap a1, 2026-12-02). Up to 512 px the macrotile grid (4x4 macrotiles of 4x4 tiles), ISP_RGN 0x14, 0xf18 = 0x00040004, the region headers (1280 B) and the TPC (2 KiB) do not change.
usage: j81_gfx_resize.py IN.gfx OUT.gfx NAME [SIZE=256 | WxH] [--rgb] [--wide-grid] [--window WxH] [--target-va 0x40000000] [--cover]      SIZE is N (square) or WxH (non-square, e.g. 512x128; both multiples of 32). v2 (request 97) also writes the grid words that scale with the size (TE_MTILE1/2 W+0x3b4/0x3b8, 0xc20 W+0x3bc, 0xf18, ISP_RGN) per Orchard s8003_rt_derive, and an ext_sizes line (3D W+0x38, TPC bytes, region-header bytes, target bytes) that the builder puts in the blob header for module h121. Up to 512 px per side these equal the old fixed values; beyond 512 --wide-grid is needed (up to 2048) and the module must be h121 or later; the sizes above 512 are untested on J81. (--rgb: swap the clear colour's R and B so that the target's raw bytes (R, G, B, A) read as the display's B, G, R, X: red stays red on /dev/fb0)
Edits: rt_w/rt_h; tiles; TA block W+0x3ac (tiling: (h-1) << 16 | (w-1)) and W+0x3b0 ((ty-1) << 12 | (tx-1)); the VDM/PPP page: TERMINATE0 (+0x804: clip_right << 18 | clip_top << 9 | clip_bottom, tile units, inclusive; +0x100 is the PPP varying-state header 0x001c0000 and is NOT touched: the first version of this tool wrote TERMINATE0 there, which corrupted the state block and hung every resized TA, request 96), REGION_CLIP0/1 (+0x174/+0x178: low bits = tx-1 / ty-1), the four viewport words (+0x17c..+0x188: size/2 as f32).
The 3D record's scale words are recomputed by the builder from rt_w/rt_h; build the blob with J81_RT_LINEAR=1 and set blob flag bit 27 (0x8000000) for the 256 KiB target."""
import struct, sys

src, dst, name = sys.argv[1:4]
dim = sys.argv[4] if len(sys.argv) > 4 and not sys.argv[4].startswith("--") else "256"
w, h = (int(a) for a in dim.lower().split("x")) if "x" in dim.lower() else (int(dim), int(dim))
rgb = "--rgb" in sys.argv
wide = "--wide-grid" in sys.argv
win = None   # --window WxH (request 97 rank 4): the PBE writes only a window (the top-left WxH corner, stride = W) of the render: every grid/TA/TE/clip word follows the full size, the viewport is centred in the window, the PBE stride/maxclip and the checked word count follow the window
if "--window" in sys.argv:
    ww_, wh_ = sys.argv[sys.argv.index("--window") + 1].lower().split("x")
    win = (int(ww_), int(wh_))
tva = None   # --target-va 0x40000000 (h122 host target): the render target's GPU VA, the u64 at +0x100 of the programs page (0x240000 in g5i)
if "--target-va" in sys.argv:
    tva = int(sys.argv[sys.argv.index("--target-va") + 1], 0)
cover = "--cover" in sys.argv   # full-coverage: the g5i triangle spans NDC -0.5..0.5 (the middle quarter of the viewport); offset 1.25 x size and scale 3 x size put its right-angle corner at -0.25 x size and its legs to 2.75 x size, so it covers every pixel of the screen (hypotenuse: (x + 0.25 W) / 3W + (y + 0.25 H) / 3H = 1 is past the far corner at 0.83)
lim = 2048 if wide else 512
assert w % 32 == 0 and h % 32 == 0 and 32 <= w <= lim and 32 <= h <= lim, f"sides must be multiples of 32 up to {lim} px (512 keeps the 4x4 macrotile grid; --wide-grid lifts it, unverified)"
tx, ty = w // 32, h // 32
# Orchard s8003_rt_derive (request 97): tiles per macrotile mx = round_up(ceil(tx/4), 4), my likewise (always 4 x 4 macrotiles); padded grid px = 4mx, py = 4my tiles
mx = (-(-tx // 4) + 3) // 4 * 4
my = (-(-ty // 4) + 3) // 4 * 4
px, py = 4 * mx, 4 * my
np2 = 1
while np2 < max(px, py):
    np2 *= 2
vw, vh = win if win else (w, h)   # the viewport size: the window when there is one, so the triangle lands inside it
ext = (mx * my * 5, 8 * np2 * np2, 5 * px * py, (win[0] * win[1] if win else w * h) * 4)   # 3D W+0x38, TPC bytes, region-header bytes, target bytes (module h121 ext block)
size = w if w == h else f"{w}x{h}"
f32 = lambda v: struct.unpack("<I", struct.pack("<f", v))[0]
res = []
for l in open(src).read().splitlines():
    k = l.split(" ", 1)[0]
    if k == "name":
        l = f"name {name}"
    elif k == "change":
        l = f"change {w}x{h} render target (j81_gfx_resize.py)"
    elif k == "rt_w":
        l = f"rt_w {w}"
    elif k == "rt_h":
        l = f"rt_h {h}"
    elif k == "rt_layout":
        l = "rt_layout linear"
    elif k == "tiles":
        l = f"tiles {tx} {ty}"
    elif k == "clear_rgba_f32" and rgb:
        r, g, b, a = l.split(" ", 1)[1].split()
        l = f"clear_rgba_f32 {b} {g} {r} {a}"
    elif k == "ta_block32_at_W+0x3a4":
        t = l.split(" ", 1)[1].split()
        t[2] = f"{(h - 1) << 16 | (w - 1):08x}"          # W+0x3ac
        t[3] = f"{(ty - 1) << 12 | (tx - 1):08x}"              # W+0x3b0
        t[4] = f"{mx << 18 | 2 * mx << 9 | 3 * mx:08x}"        # W+0x3b4 TE_MTILE1 (request 97)
        t[5] = f"{my << 18 | 2 * my << 9 | 3 * my:08x}"        # W+0x3b8 TE_MTILE2
        t[6] = f"{mx * my:08x}"                                # W+0x3bc 0xc20
        l = k + " " + " ".join(t)
    elif k == "td_block32_at_W+0x3a0":
        t = l.split(" ", 1)[1].split()
        t[0] = f"{mx << 16 | my:08x}"                          # 0xf18 ISP_MTILE_SIZE
        l = k + " " + " ".join(t)
    elif k == "td_block64_at_W+0x58":
        t = l.split(" ", 1)[1].split()
        t[10] = f"{mx * my * 5 // 4:016x}"                     # W+0xa8 ISP_RGN
        l = k + " " + " ".join(t)
    elif k == "vdm_hex":
        b = bytearray(bytes.fromhex(l.split(" ", 1)[1]))
        assert struct.unpack_from("<I", b, 0x100)[0] == 0x001c0000 and struct.unpack_from("<I", b, 0x17c)[0] == f32(16.0), "not the g5i PPP page"
        assert struct.unpack_from("<I", b, 0x800)[0] == 0x02000000 and struct.unpack_from("<I", b, 0x804)[0] == 0, "no pres_terminate header at +0x800"
        struct.pack_into("<I", b, 0x804, (tx - 1) << 18 | (ty - 1))                                  # TERMINATE0 (+0x100 = varying header, left alone)
        struct.pack_into("<I", b, 0x174, 0x80000000 | (tx - 1))                                      # REGION_CLIP0
        struct.pack_into("<I", b, 0x178, ty - 1)                                                     # REGION_CLIP1
        for o, v in ((0x17c, vw), (0x180, vw), (0x184, vh), (0x188, vh)):                                # viewport: x offset, x scale, y offset, y scale (Mesa order)
            struct.pack_into("<I", b, o, f32(v / 2.0))
        if cover:
            for o, v in ((0x17c, 1.25 * vw), (0x180, 3.0 * vw), (0x184, 1.25 * vh), (0x188, 3.0 * vh)):
                struct.pack_into("<I", b, o, f32(v))
        l = "vdm_hex " + b.hex()
    elif k == "prog_hex" and (rgb or tva is not None):
        b = bytearray(bytes.fromhex(l.split(" ", 1)[1]))
        if rgb:
            pat = struct.pack("<4f", 1.0, 0.0, 0.0, 1.0)
            i = bytes(b).find(pat)
            assert i >= 0, "clear colour floats not found in the programs page"
            b[i:i + 16] = struct.pack("<4f", 0.0, 0.0, 1.0, 1.0)
        if tva is not None:
            assert struct.unpack_from("<Q", b, 0x100)[0] == 0x240000, "target VA constant not at programs page +0x100"
            struct.pack_into("<Q", b, 0x100, tva)
        l = "prog_hex " + b.hex()
    res.append(l)
if win:
    res.append(f"win_w {win[0]}")
    res.append(f"win_h {win[1]}")
res.append("ext_sizes " + " ".join(str(v) for v in ext))      # module h121 ext block (request 97): 3D W+0x38, TPC bytes, region bytes, target bytes
open(dst, "w").write("\n".join(res) + "\n")
open(dst + ".expect", "w").write(open(src + ".expect").read())
print(name, size, "rgb" if rgb else "")
