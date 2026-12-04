#!/usr/bin/env python3
"""Pack the J81 clear payload (research/2026-11-28-j81-request45-graphics-words-result/payloads/g2-clear32.gfx: an empty TA, then a 3D job that clears a 32x32 target to 0xff0000ff) into an A8RPLAY1 replay for our copy of Orchard's static runner: `a8-gpu-drm compute FILE.rpl` (stage C3: patch 12c, the A8X fragment job). The runner calls every replay with a STORE check "compute"; here the check is 1024 dwords of the clear value at the target.

usage: gen_j81_clear_rpl.py GFX OUT.rpl [--pairs N] [--tri]
  --pairs 2   two render pairs (empty TA + 3D) with a RPL_BARRIER between them, the second on HWRT data index 1: a second render in the same VM (request 101 t3 rank 5)
  --tri       GFX is g5i.gfx (the triangle): the VDM page is relocated with the ten PPP_STATE0 address-MSB bytes (request 101 t5), the programs page gets the EOT target and the vertex marker store moved (+0x528 -> 0x01200103) and a marker BO at 0x1_00203000; the check counts the target: 904 words 0xff0000ff and 120 words 0xff00ff00

Two jobs on one render context and HWRT dataset (as gen_j81_ta_rpl.py): the empty geometry job, then the fragment job whose command is the Rogue fragment main stream (376 bytes: scissor/dbias/oclqry/zlsctl/zload/stencil bases, pbe_word[8][3], tpu_border, pds_bgnd[3], pds_pr_bgnd[3], usc_clear_register[8], usc_pixel_output_ctrl, isp_bgobjdepth, isp_bgobjvals, isp_aa, isp_ctl, event_pixel_pds_info, view_idx, event_pixel_pds_data, zls_stride, sls_stride; the A8X has none of the feature-gated fields) + the Apple G5P fragment extension (ext header type FRAG_G5P = 2: (2 << 29) | 1 = 0x40000001; background_texture, zls[6], sample_positions, background[8], eot[4], eot_resume[4], restore[4], pixel_output_width, flags = 160 bytes). Values are the module's working 3D record (the .gfx td blocks): background[0] 0x1000, [1] 0x1040, [4] 0x1060, [6] 0x800000, [7] 0x800000; eot[0] 0x10c0, eot[1] 0x10e0, eot[2] 0x202 (the kernel doubles its shared size for the A8X: 0x402); isp_bgobjdepth 0x3f800000, isp_bgobjvals 0x300; pbe_word[0] = the gfx's PBE words (REG_WORD0/1), the other seven the empty pair {0x40, 0x400000000000}. The render target address is a u64 in the programs page (+0x100), moved from 0x240000 to the output BO.
Pass = the runner's STORE check (all 1024 dwords of the target equal the clear value) and no fault line in dmesg."""
import struct, sys

VDM_VA, PROG_VA, SCR_VA, TPC_VA, RGN_VA = 0x100231000, 0x300001000, 0x100390000, 0x100300000, 0x100380000
MT_VA, VH_VA, RTC_VA, ML0_VA, ML1_VA, FL0_VA, FL1_VA = 0x100310000, 0x100320000, 0x100330000, 0x100340000, 0x100350000, 0x100360000, 0x100370000
OUT_VA = 0x1003a0000
HALT, HDATA = 0x1490, 0x1480

def rec(t, p):
    return struct.pack("<II", t, len(p)) + p

def page(b):
    return b + bytes(4096 - len(b) % 4096) if len(b) % 4096 else b

def main():
    gfx, dst = sys.argv[1], sys.argv[2]
    pairs = int(sys.argv[sys.argv.index("--pairs") + 1]) if "--pairs" in sys.argv else 1
    full = "--full" in sys.argv   # the whole panel: a j81_gfx_resize.py 1536x2048 --wide-grid --cover g5i gfx, linear target at the PBE, every pixel the triangle colour
    tri = "--tri" in sys.argv or full
    variant = sys.argv[sys.argv.index("--variant") + 1] if "--variant" in sys.argv else None   # request 103: apply the researcher's t5 edit list for this variant (3a, 3b-32, 3b-full, 2) to the vdm/prog pages; the clear-colour check is replaced by a dump + panel show
    texmode = sys.argv[sys.argv.index("--tex") + 1] if "--tex" in sys.argv else None   # request 104: an 8x8 RGBA8 texture BO at 0x1_01000000: tw (x on the even index bits), alt (y on the even bits), lin (rows of 8)
    motion = sys.argv[sys.argv.index("--motion") + 1] if "--motion" in sys.argv else None   # request 106: slide:AMP:NFRAMES (viewport x offset, ping-pong AMP px), rot:NFRAMES (CPU-rotated vertices through the UBO at 0x1_00204000; variants A2/A2T), col:NFRAMES (flat colour at programs +0x460 alternating green/red)
    edits_tsv = sys.argv[sys.argv.index("--edits") + 1] if "--edits" in sys.argv else None
    kv = {}
    for l in open(gfx).read().splitlines():
        if " " in l:
            k, v = l.split(" ", 1)
            kv[k] = v
    w, h = int(kv["rt_w"]), int(kv["rt_h"])
    assert (w, h) == ((1536, 2048) if full else (32, 32))
    vdm = bytearray(bytes.fromhex(kv["vdm_hex"]))
    prog = bytearray(bytes.fromhex(kv["prog_hex"]))
    nz = {o: struct.unpack_from("<I", vdm, o)[0] for o in range(0, 0x1000, 4) if struct.unpack_from("<I", vdm, o)[0]}
    if not tri:
        assert nz == {0: 0x300, 4: 0x231040, 8: 0xc0000000, 0x40: 0x2000000}, {hex(k): hex(v) for k, v in nz.items()}
        struct.pack_into("<I", vdm, 0, 0x301)            # PPP_STATE0 address MSB = 1 (VA 0x1_00231040)
    else:
        assert full or variant or len(nz) == 61, len(nz)
        for o, v in ((0x10, 0x400), (0x20, 0x600), (0x28, 0x200), (0x30, 0x200), (0x38, 0x600), (0x40, 0x900), (0x48, 0x300), (0x50, 0x200), (0x58, 0x400), (0x70, 0x300)):
            assert nz[o] == v and 0x231000 <= nz[o + 4] < 0x232000, (hex(o), hex(nz[o]), hex(nz[o + 4]))
            struct.pack_into("<I", vdm, o, v | 1)        # PPP_STATE0 low byte = the address MSB (bits 39:32): 1 (VA 0x1_00231xxx); PPP_STATE1 (bits 31:2) unchanged
        assert nz[0x78] == 0xc0000000 and nz[0x800] == 0x02000000
    tx, ty = w // 32, h // 32
    mx, my = -(-(-(-tx // 4)) // 4) * 4, -(-(-(-ty // 4)) // 4) * 4   # Orchard s8003_rt_derive
    np2 = 1
    while np2 < max(4 * mx, 4 * my):
        np2 *= 2
    tpc_bytes, rgn_dwords = 8 * np2 * np2, (mx * my * 5 + 3) // 4
    assert struct.unpack_from("<Q", prog, 0x100)[0] == 0x240000
    struct.pack_into("<Q", prog, 0x100, OUT_VA)          # the render target address in the end-of-tile program's data
    if tri:                                              # the vertex USC's marker store: VA 0x0_00203fc0 (mov_imm r2 = 0x203fc0, r3 = high half) -> 0x1_00203fc0
        assert struct.unpack_from("<I", prog, 0x528)[0] == 0x01200101, hex(struct.unpack_from("<I", prog, 0x528)[0])
        struct.pack_into("<I", prog, 0x528, 0x01200103)
    if variant:
        for l in open(edits_tsv).read().splitlines()[1:]:
            v, pg, off, old, new = l.split("\t")[:5]
            if v != variant:
                continue
            if full and pg == "vdm" and off == "0x17c":
                continue   # the 32x32 viewport offset (16.0) of the A2a row; the full panel's is 768.0 and the --motion record rewrites it every frame
            buf = vdm if pg == "vdm" else prog
            o = int(off, 16)
            cur = struct.unpack_from("<I", buf, o)[0]
            assert cur == int(old, 16), (variant, pg, off, hex(cur), old)   # the researcher's base must be ours
            struct.pack_into("<I", buf, o, int(new, 16))
    for i_, a_ in enumerate(sys.argv):   # hardening: --poke prog|vdm:OFF:VALUE (hex) overwrites a word after the edits, to provoke faults and hangs on purpose
        if a_ == "--poke":
            pg_, off_, val_ = sys.argv[i_ + 1].split(":")
            struct.pack_into("<I", vdm if pg_ == "vdm" else prog, int(off_, 16), int(val_, 16))
    td32 = [int(x, 16) for x in kv["td_block32_at_W+0x3a0"].split()]
    td64 = [int(x, 16) for x in kv["td_block64_at_W+0x58"].split()]
    assert len(td32) == 11 and (full or (td32[0] == 0x00040004 and td32[7] == 0x202))
    # --- geometry command (as gen_j81_ta_rpl.py)
    main_g = struct.pack("<IIQQIIII", 40, 0, VDM_VA, 0, 0, 0, 0, 0)
    scr = [SCR_VA + 0x20 + 4 * k for k in range(4)] + [SCR_VA + 0x6240, SCR_VA + 0x6040]
    ctx0 = [0x24001002, 0x00030005, HALT, 0, 0x00004820, HDATA]
    ctx1 = [0x21001002, 0x00030021, HALT, 0, 0x00004820, HDATA]
    ext_g = struct.pack("<II", (2 << 29) | 1, 0) + struct.pack("<Q", 0) + struct.pack("<6Q", *scr) + struct.pack("<QQ", 0x1140, 0)
    ext_g += struct.pack("<12I", *ctx0, *ctx1) + struct.pack("<8I", *([0] * 8)) + struct.pack("<4I", 0, 0, 0, 0)
    geom = main_g + ext_g
    assert len(geom) == 216
    # --- fragment command
    pbe = [(td64[32 + 2 * i], td64[33 + 2 * i], 0) for i in range(8)]
    assert pbe[1] == (0x40, 0x400000000000, 0), pbe[1]
    if full:   # a LINEAR target (request 91): memlayout 0, linestride (w - 1) >> 1 in 2-pixel units, maxclip h - 1 | (w - 1) << 32
        pbe[0] = (pbe[0][0] & 0xffffffff | (0x02000000 | (((w - 1) >> 1) << 2)) << 32, (h - 1) | (w - 1) << 32, 0)
    bg = [td64[11] & 0xffffffff, td64[11] >> 32, 0, 0, td64[13] & 0xffffffff, td64[13] >> 32, td64[14] & 0xffffffff, td64[14] >> 32]
    main_f = struct.pack("<I", 376) + struct.pack("<I", 0)
    main_f += struct.pack("<6Q", 0, 0, 0, 0, 0, 0)       # isp_scissor_base, dbias, oclqry, zlsctl, zload_store, stencil_load_store
    for p3 in pbe:
        main_f += struct.pack("<3Q", *p3)
    main_f += struct.pack("<Q", 0) + struct.pack("<3Q", 0, 0, 0) + struct.pack("<3Q", 0, 0, 0)   # tpu_border, pds_bgnd[3], pds_pr_bgnd[3]
    main_f += struct.pack("<8I", *([0] * 8))             # usc_clear_register[8]
    main_f += struct.pack("<10I", 0, td32[1], td32[2], 0, 0, 0, 0, 0, 0, 0)   # usc_pixel_output_ctrl, isp_bgobjdepth, isp_bgobjvals, isp_aa, isp_ctl, event_pixel_pds_info, view_idx, event_pixel_pds_data, zls_stride, sls_stride
    assert len(main_f) == 376, len(main_f)
    ext_f = struct.pack("<II", (2 << 29) | 1, 0)         # FRAG_G5P ext header + padding to the u64 background_texture
    ext_f += struct.pack("<Q", 0) + struct.pack("<6Q", *([0] * 6)) + struct.pack("<Q", 0)    # background_texture, zls[6], sample_positions
    ext_f += struct.pack("<8I", *bg) + struct.pack("<4I", td32[6], td32[5], td32[7], 0) + struct.pack("<4I", 0, 0, 0, 0) + struct.pack("<4I", 0, 0, 0, 0)
    ext_f += struct.pack("<II", 0, 0)                    # pixel_output_width (0: 2), flags
    frag = main_f + ext_f
    assert len(frag) == 376 + 160, len(frag)
    out = [b"A8RPLAY1" + struct.pack("<I", 1), rec(10, ("%s: empty TA + 3D clear on the A8X (gen_j81_clear_rpl.py)" % gfx.split("/")[-1]).encode())]
    tpc_sz, rgn_sz = (0x8000, 0x8000) if full else (0x1000, 0x2000)
    rgn_step = 0x4000 if full else 0x1000
    bos = [(VDM_VA, 0x1000, 0, bytes(vdm)), (PROG_VA, 0x1000, 0, bytes(prog)), (SCR_VA, 0x8000, 0, None), (TPC_VA, tpc_sz, 0, None),
           (RGN_VA, rgn_sz, 0, None), (MT_VA, 0x1000, 0, None), (VH_VA, 0x1000, 0, None), (RTC_VA, 0x1000, 0, None),
           (ML0_VA, 0x10000, 1, None), (ML1_VA, 0x10000, 1, None), (FL0_VA, 0x1000, 1, None), (FL1_VA, 0x1000, 1, None),
           (OUT_VA, w * h * 4 if full else 0x1000, 0, None if full else struct.pack("<1024I", *([0xdead0001] * 1024)))]
    anim_recs = []
    if motion:
        import math
        kind, *mp = motion.split(":")
        fdelay = 16
        if kind == "slide":   # PPP viewport x offset (vdm +0x17c): base + a triangle wave of amplitude AMP pixels
            amp, nf = float(mp[0]), int(mp[1])
            base = struct.unpack("<f", struct.pack("<I", struct.unpack_from("<I", vdm, 0x17c)[0]))[0]
            frames = b""
            for k in range(nf):
                ph = (k % nf) / nf
                tri_w = 4 * abs(ph - 0.5) - 1   # -1..1..-1
                frames += struct.pack("<f", base + amp * tri_w)
            anim_recs.append(rec(14, struct.pack("<QIIII", VDM_VA + 0x17c, 4, nf, fdelay, 0) + frames))
        elif kind == "rot":   # the UBO vertex fetch (A2/A2T): vertex i = {x, y, R|u, G|v} at 0x1_00204000 + 16 i; rotated about the centroid in PIXEL space
            nf = int(mp[0])
            sx, sy = w / 2.0, h / 2.0
            v0 = [(-0.5, -0.5, 0.0, 0.0), (0.5, -0.5, 1.0, 0.0), (-0.5, 0.5, 0.0, 1.0)]
            cx, cy = sum(v[0] for v in v0) / 3, sum(v[1] for v in v0) / 3
            def verts(a):
                o = b""
                for (x, y, u, v) in v0:
                    px, py = (x - cx) * sx, (y - cy) * sy
                    rx, ry = px * math.cos(a) - py * math.sin(a), px * math.sin(a) + py * math.cos(a)
                    o += struct.pack("<4f", rx / sx, ry / sy, u, v)
                return o
            ubo0 = struct.pack("<4I", 0xbf000000, 0xbf000000, 0, 0) + struct.pack("<4I", 0x3f000000, 0xbf000000, 0x3f800000, 0) + struct.pack("<4I", 0xbf000000, 0x3f000000, 0, 0x3f800000)
            ubo_bo = (0x100204000, 0x1000, 0, ubo0)
            frames = b"".join(verts(2 * math.pi * k / nf) for k in range(nf))
            anim_recs.append(rec(14, struct.pack("<QIIII", 0x100204000, 48, nf, fdelay, 0) + frames))
        elif kind == "tex":   # A1d: the CPU rewrites the 64 texels (T3 bilinear / T2 nearest) every frame, alternating pattern A (the usual gradient) and B (both channels complemented); N frames, frame 0 = A, so an odd N ends on A
            nf = int(mp[0])
            def mort_(a, b):
                return sum(((a >> i & 1) << (2 * i)) | ((b >> i & 1) << (2 * i + 1)) for i in range(3))
            def pat(inv):
                t = [0] * 64
                for y_ in range(8):
                    for x_ in range(8):
                        r_, g_ = 32 * x_ + 16, 32 * y_ + 16
                        if inv:
                            r_, g_ = 255 - r_, 255 - g_
                        t[mort_(x_, y_)] = 0xff000000 | 0x80 << 16 | g_ << 8 | r_
                return struct.pack("<64I", *t)
            anim_recs.append(rec(14, struct.pack("<QIIII", 0x101000000, 256, nf, 16, 0) + b"".join(pat(k % 2) for k in range(nf))))
        elif kind == "cube":   # rotating textured depth-tested cube (j81_cube.py): variant T2 (nearest) + the 36-vertex UBO program, index count 36, ISPA depth LESS+writes
            import j81_cube
            nf = int(mp[0])
            assert struct.unpack_from("<I", vdm, 0x64)[0] == 3 and struct.unpack_from("<I", vdm, 0x158)[0] == 0x003e0f00
            struct.pack_into("<I", vdm, 0x64, 36)
            struct.pack_into("<I", vdm, 0x158, 0x00120f00)
            code = j81_cube.vertex_program()
            prog[0x500:0x644] = bytes(0x144)
            prog[0x500:0x500 + len(code)] = code
            bos[0] = (VDM_VA, 0x1000, 0, bytes(vdm))      # the pages were copied into the BO list before this block: refresh them
            bos[1] = (PROG_VA, 0x1000, 0, bytes(prog))
            ubo_bo = (0x100204000, 0x1000, 0, j81_cube.frame(0, nf, w, h))
            anim_recs.append(rec(14, struct.pack("<QIIII", 0x100204000, 1152, nf, 16, 0) + b"".join(j81_cube.frame(k, nf, w, h) for k in range(nf))))
        elif kind == "stress":   # hardening: N random small triangles at random depths through the cube vertex program (one frame, UBO sized to the table)
            import j81_cube
            nt = int(mp[0])
            assert nt * 96 <= 0x2c000, "UBO would run into the VDM BO at 0x1_00231000"
            assert struct.unpack_from("<I", vdm, 0x64)[0] == 3 and struct.unpack_from("<I", vdm, 0x158)[0] == 0x003e0f00
            struct.pack_into("<I", vdm, 0x64, 3 * nt)
            struct.pack_into("<I", vdm, 0x158, 0x00120f00)
            code = j81_cube.vertex_program()
            prog[0x500:0x644] = bytes(0x144)
            prog[0x500:0x500 + len(code)] = code
            bos[0] = (VDM_VA, 0x1000, 0, bytes(vdm))
            bos[1] = (PROG_VA, 0x1000, 0, bytes(prog))
            tab = j81_cube.stress_vertices(nt)
            ubo_bo = (0x100204000, (len(tab) + 4095) // 4096 * 4096, 0, tab)
        elif kind == "stressw":   # hardening: TOTAL triangles drawn from a 4096-vertex table by masking the vertex index (i & 4095): primitive count far beyond the table size
            import j81_cube
            nt = int(mp[0])
            assert struct.unpack_from("<I", vdm, 0x64)[0] == 3 and struct.unpack_from("<I", vdm, 0x158)[0] == 0x003e0f00
            struct.pack_into("<I", vdm, 0x64, 3 * nt)
            struct.pack_into("<I", vdm, 0x158, 0x00120f00)
            code = j81_cube.vertex_program(mask=4095)
            prog[0x500:0x644] = bytes(0x144)
            prog[0x500:0x500 + len(code)] = code
            bos[0] = (VDM_VA, 0x1000, 0, bytes(vdm))
            bos[1] = (PROG_VA, 0x1000, 0, bytes(prog))
            tab = j81_cube.stress_vertices(1366)[:4096 * 32]
            ubo_bo = (0x100204000, len(tab), 0, tab)
        elif kind == "hang":   # hardening: hang:N:K = an N-frame loop whose frame K points the triangle's fragment kick (programs +0x6c0, variant 2/T) at an unmapped USC address
            nf, kb = int(mp[0]), int(mp[1])
            anim_recs.append(rec(14, struct.pack("<QIIII", PROG_VA + 0x6c0, 4, nf, 0, 0) + b"".join(struct.pack("<I", 0x00100000 if k == kb else 0x00001700) for k in range(nf))))
        elif kind == "col":
            nf = int(mp[0])
            g, r = struct.pack("<4f", 0, 1, 0, 1), struct.pack("<4f", 1, 0, 0, 1)
            anim_recs.append(rec(14, struct.pack("<QIIII", PROG_VA + 0x460, 16, nf, 0, 0) + b"".join(g if k % 2 == 0 else r for k in range(nf))))
        else:
            raise SystemExit("unknown --motion " + motion)
    if motion and (motion.startswith("rot") or motion.startswith("cube") or motion.startswith("stress")):
        bos.append(ubo_bo)
    if texmode:
        def mort(a, b):   # a on the even bits, b on the odd bits (3 bits each)
            return sum(((a >> i & 1) << (2 * i)) | ((b >> i & 1) << (2 * i + 1)) for i in range(3))
        tex = [0] * 64
        for ty_ in range(8):
            for tx_ in range(8):
                idx = 8 * ty_ + tx_ if texmode == "lin" else mort(ty_, tx_) if texmode == "alt" else mort(tx_, ty_)
                tex[idx] = 0xff000000 | 0x80 << 16 | (32 * ty_ + 16) << 8 | (32 * tx_ + 16)
                if texmode == "chk" and (tx_ ^ ty_) & 1:
                    tex[idx] = 0xff000000 | 0x40 << 16 | ((32 * ty_ + 16) // 3) << 8 | ((32 * tx_ + 16) // 3)
        bos.append((0x101000000, 0x1000, 0, struct.pack("<64I", *tex)))
    if tri:
        bos.append((0x100203000, 0x1000, 0, struct.pack("<1024I", *([0xdead0001] * 1024))))   # the vertex marker store lands here (0x600d7e50 + i at +0xfc0)
    for i, (va, size, kind, data) in enumerate(bos):
        out.append(rec(1, struct.pack("<IIQ", i, kind, size)))
        out.append(rec(2, struct.pack("<IIQQ", i, 0, va, size)))
        if data is not None:
            out.append(rec(3, struct.pack("<IIQ", i, 0, 0) + page(data)))
    for n, fl in enumerate((FL0_VA, FL1_VA)):
        out.append(rec(4, struct.pack("<IIQIIII", n, 0, fl, 512, 1024, 128, 80)))
    hwa = struct.pack("<QIIQQ", TPC_VA, tpc_bytes if full else 0x800, tpc_bytes if full else 0x800, VH_VA, RTC_VA)
    hwa += struct.pack("<QQQ", ML0_VA, MT_VA, RGN_VA) + struct.pack("<QQQ", ML1_VA, MT_VA + 0x800, RGN_VA + rgn_step)
    hwa += struct.pack("<II", 0, 0) + struct.pack("<IIII", w, h, 1, 1) + struct.pack("<6I", 0, 0, 0, 0, 0, 0) + struct.pack("<II", max(64, rgn_dwords) if full else 64, 0)
    assert len(hwa) == 0x88
    out.append(rec(5, struct.pack("<II", 0, 1) + hwa))
    out.append(rec(6, struct.pack("<I", 0)))
    out += anim_recs
    for n in range(pairs):
        if n:
            out.append(rec(12, b""))                                 # RPL_BARRIER: the first pair is submitted and waited for
        out.append(rec(7, struct.pack("<IIII", 0, 3, n % 2, 0) + geom))   # DRM_PVR_JOB_TYPE_GEOMETRY, FIRST | LAST, HWRT data index n % 2
        out.append(rec(7, struct.pack("<IIII", 1, 0, n % 2, 0) + frag))   # DRM_PVR_JOB_TYPE_FRAGMENT
    if variant:   # D variants (request 105): count the two triangle colours A (0xff8040ff) and B (0xff80ff40); the other variants count the clear colours
        v1, v2 = (0xff8040ff, 0xff80ff40) if variant.startswith("D") else (0xff00ff00, 0xff0000ff)
        out.append(rec(13, struct.pack("<QIIIII", OUT_VA, w * h, v1, 0, v2, 0)))   # no pass criterion: the runner prints the counts, a sample of words, and shows the target
    elif full:
        out.append(rec(13, struct.pack("<QIIIII", OUT_VA, w * h, 0xff00ff00, w * h, 0, 0)))   # RPL_CHECK_COUNTS: every word the triangle colour
    elif tri:
        out.append(rec(13, struct.pack("<QIIIII", OUT_VA, 1024, 0xff0000ff, 904, 0xff00ff00, 120)))   # RPL_CHECK_COUNTS
    else:
        out.append(rec(8, struct.pack("<QII", OUT_VA, 1024, 0xff0000ff)))
    open(dst, "wb").write(b"".join(out))
    print("%s: %d BOs, geometry %d B + fragment %d B, check 1024 dwords of 0xff0000ff at %#x" % (dst, len(bos), len(geom), len(frag), OUT_VA))

main()
