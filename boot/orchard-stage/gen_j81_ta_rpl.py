#!/usr/bin/env python3
"""Pack the J81 empty-TA payload (research/2026-11-28-j81-request45-graphics-words-result/payloads/g1-empty-ta.gfx) into an A8RPLAY1 replay for our copy of Orchard's static runner: `a8-gpu-drm ta FILE.rpl` (stage C2: patch 12b, the A8X PM set and geometry job).

usage: gen_j81_ta_rpl.py GFX OUT.rpl

What userspace would send for a geometry job alone (no fragment job): a render context, two free lists, a HWRT dataset, and one geometry job whose command stream is the Rogue geometry command + the Apple G5P extension (pvr_stream.c / pvr_stream_defs.c: main = vdm_ctrl_stream_base, tpu_border, ppp_ctrl, te_psg, vdm_context_resume_task0_size, view_idx = 40 bytes; ext header (GEOM_G5P = type 2, REGS bit 0) = 0x40000001, then scratch_base, scratch_ptr[6], ta_program, sample_positions, context_pds[2][6], resume_pds[2][4], ta_pds[4] = 216 bytes). The values are the module's working empty TA (j81-gpu.c f3_g2fr / s8003_fill_ta): ta_program 0x1140 (the TA end-of-stream program in the programs page), context PDS words {0x24001002, 0x00030005, HALT 0x1490, 0, 0x4820, 0x1480} / {0x21001002, 0x00030021, ...}, scratch pointers at scratch + 0x20 + 4k, scratch + 0x6240, scratch + 0x6040.
Heaps (t7000_heaps): general 0x1_00000000, PDS 0x3_00000000 (the RGNHDR heap 0x5_00000000 is hidden unless the device has quirk 63142, so the region headers sit in the general heap): the module's low VAs cannot be mapped, so the VDM page is moved to 0x1_00231000 (the PPP block address in PPP_STATE1 (0x231040) keeps its low 32 bits and PPP_STATE0 (+0, 0x300: size 3 words) gets address MSB 1 -> 0x301; +8 is STREAM_TERMINATE 0xc0000000, +0x40 the PPP terminate block) and the programs page keeps its PDS-heap VA 0x3_00001000.
Pass = the job retires (the syncobj signals); the first region-header dwords are printed."""
import struct, sys

VDM_VA, PROG_VA, SCR_VA, TPC_VA, RGN_VA = 0x100231000, 0x300001000, 0x100390000, 0x100300000, 0x100380000
MT_VA, VH_VA, RTC_VA, ML0_VA, ML1_VA, FL0_VA, FL1_VA = 0x100310000, 0x100320000, 0x100330000, 0x100340000, 0x100350000, 0x100360000, 0x100370000
HALT, HDATA = 0x1490, 0x1480

def rec(t, p):
    return struct.pack("<II", t, len(p)) + p

def page(b):
    return b + bytes(4096 - len(b) % 4096) if len(b) % 4096 else b

def main():
    gfx, dst = sys.argv[1], sys.argv[2]
    kv = {}
    for l in open(gfx).read().splitlines():
        if " " in l:
            k, v = l.split(" ", 1)
            kv[k] = v
    w, h = int(kv["rt_w"]), int(kv["rt_h"])
    vdm = bytearray(bytes.fromhex(kv["vdm_hex"]))
    prog = bytes.fromhex(kv["prog_hex"])
    assert len(vdm) == 0x1000 and len(prog) == 0x1000
    assert int(kv["vdm_va"], 0) == 0x231000 and int(kv["prog_va"], 0) == PROG_VA
    nz = {o: struct.unpack_from("<I", vdm, o)[0] for o in range(0, 0x1000, 4) if struct.unpack_from("<I", vdm, o)[0]}
    assert nz == {0: 0x300, 4: 0x231040, 8: 0xc0000000, 0x40: 0x2000000, 0x44: 0x40001}, "not the empty-TA VDM stream: " + str({hex(k): hex(v) for k, v in nz.items()})
    struct.pack_into("<I", vdm, 0, 0x301)               # PPP_STATE0: its low byte is the address MSB of the PPP block (VA 0x1_00231040 = PPP_STATE1 0x231040 + MSB 1); +8 is STREAM_TERMINATE 0xc0000000
    # the command stream
    main_stream = struct.pack("<IIQQIIII", 40, 0, VDM_VA, 0, 0, 0, 0, 0)
    assert len(main_stream) == 40
    scr = [SCR_VA + 0x20 + 4 * k for k in range(4)] + [SCR_VA + 0x6240, SCR_VA + 0x6040]
    ctx0 = [0x24001002, 0x00030005, HALT, 0, 0x00004820, HDATA]
    ctx1 = [0x21001002, 0x00030021, HALT, 0, 0x00004820, HDATA]
    ext = struct.pack("<I", (2 << 29) | 1) + struct.pack("<I", 0)        # header + padding to the u64 scratch_base
    ext += struct.pack("<Q", 0) + struct.pack("<6Q", *scr) + struct.pack("<QQ", 0x1140, 0)
    ext += struct.pack("<12I", *ctx0, *ctx1) + struct.pack("<8I", *([0] * 8)) + struct.pack("<4I", 0, 0, 0, 0)
    cmd = main_stream + ext
    assert len(cmd) == 40 + 8 + 8 + 48 + 16 + 48 + 32 + 16, len(cmd)
    out = [b"A8RPLAY1" + struct.pack("<I", 1), rec(10, ("%s: empty TA on the A8X (gen_j81_ta_rpl.py)" % gfx.split("/")[-1]).encode())]
    bos = [  # (va, size, kind, data)
        (VDM_VA, 0x1000, 0, bytes(vdm)), (PROG_VA, 0x1000, 0, prog), (SCR_VA, 0x8000, 0, None), (TPC_VA, 0x1000, 0, None),
        (RGN_VA, 0x2000, 0, None), (MT_VA, 0x1000, 0, None), (VH_VA, 0x1000, 0, None), (RTC_VA, 0x1000, 0, None),
        (ML0_VA, 0x10000, 1, None), (ML1_VA, 0x10000, 1, None), (FL0_VA, 0x1000, 1, None), (FL1_VA, 0x1000, 1, None)]
    for i, (va, size, kind, data) in enumerate(bos):
        out.append(rec(1, struct.pack("<IIQ", i, kind, size)))
        out.append(rec(2, struct.pack("<IIQQ", i, 0, va, size)))
        if data is not None:
            out.append(rec(3, struct.pack("<IIQ", i, 0, 0) + page(data)))
    for n, fl in enumerate((FL0_VA, FL1_VA)):           # initial 512, max 1024, grow 128, threshold 80 pages (multiples of 4)
        out.append(rec(4, struct.pack("<IIQIIII", n, 0, fl, 512, 1024, 128, 80)))
    hw = struct.pack("<QIIQQ", TPC_VA, 0x800, 0x800, VH_VA, RTC_VA)
    hw += struct.pack("<QQQ", ML0_VA, MT_VA, RGN_VA) + struct.pack("<QQQ", ML1_VA, MT_VA + 0x800, RGN_VA + 0x1000)
    hw += struct.pack("<II", 0, 0) + struct.pack("<IIII", w, h, 1, 1) + struct.pack("<6I", 0, 0, 0, 0, 0, 0)
    hw += struct.pack("<II", 64, 0)                      # region_header_size (dwords), handle (set by the kernel)
    assert len(hw) == 0x88, len(hw)
    out.append(rec(5, struct.pack("<II", 0, 1) + hw))
    out.append(rec(6, struct.pack("<I", 0)))             # DRM_PVR_CTX_TYPE_RENDER
    out.append(rec(7, struct.pack("<IIII", 0, 3, 0, 0) + cmd))   # DRM_PVR_JOB_TYPE_GEOMETRY, CMD_FIRST | CMD_LAST, data index 0
    out.append(rec(11, struct.pack("<Q", RGN_VA)))       # RPL_CHECK_TA
    open(dst, "wb").write(b"".join(out))
    print("%s: %d BOs, HWRT %dx%d, command %d B" % (dst, len(bos), w, h, len(cmd)))

main()
