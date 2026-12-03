#!/usr/bin/env python3
"""Build the position-independent F3a blob for kernel/j81-gpu (plan: research/2026-11-26-j81-f3a-plan.md).

The blob is the first 0x101000 bytes of the module's 8 MiB DMA region:
  0x000000..0x0a5fff  firmware heap image (GPU VA 0xe1c0000000 + offset; every pointer in it is heap-relative, so no physical address)
  0x100000            header: magic 'F3A1', nwords, rel_idx, ev_ctl_off, ev_buf_off, heap_used, cat_hi_idx, cat_lo_idx
  0x100040            ConfigRAM word template (31 words; BIF_CAT_BASE0 words are patched by the module's f3load)
Firmware bytes (the Apple META LDR) come from a private, git-ignored file; the blob is written to a private directory too.

Layout and field values: requests 4 (appendix-t2-ddk.md sec. 3/4), 8, 12, 13. Every value marked GUESS below is not decoded from the
kext yet (research request 14): the first-boot run may fail on exactly those.

usage: j81_f3a_build.py LDR_IMAGE OUT_DIR [CFG_2F0] [WINDOWS] [PTFLAGS] [E234] [CTL20] [ZPAGE] [ALIAS] [INVAL] [GOV] [STAMP] [JOB] [PAYLOAD_FILE|-] [J2_FILE]   (OUT_DIR must not exist and must be git-ignored; CFG_2F0 = u64 for config +0x2f0, default 0; WINDOWS=1 fills the MMIO window table and tells the module to map the pages; PTFLAGS=1 asks the module for SLC-bypass + PM/META-protect PTE flags on the heap and SLC-bypass on the windows, Orchard's A8/A9 flags; E234=1 fills the perf-state table (E2), the POLICY minimum (E3) and the hardware-object fields (E4) and tells the module to map the four objects and stamp POLICY +0x8f8)
"""
import hashlib
import os
import struct
import subprocess
import sys
from pathlib import Path

HEAP_USED = 0xA6000
HDR = 0x100000
BLOB_SIZE = HDR + 0x2000   # header page + J2 pipeline-heap image page
FW = 0xC0000000  # fwaddr(x) = heap_offset | 0xC0000000 (heap region)

# heap object offsets (all 4 KiB aligned; sizes from request 4 appendix t2)
FWBUF = 0x000000          # 0x212b4 from the layout tool, ends 0x22000
ROOT, STATE, CONFIG = 0x022000, 0x024000, 0x027000
BLK990, BLK8E0, BLK8C0, BLK938, BLK28, BLK84 = 0x028000, 0x029000, 0x02A000, 0x02B000, 0x02C000, 0x02D000
BLK218, BLK3F8, BLK3F0, BLK400 = 0x02E000, 0x02F000, 0x030000, 0x031000   # sizes unresolved (accel slots 0x760/0x990): 4 KiB each, zero
RINGS = {  # name: (ctl, buf)
    "TA": (0x040000, 0x041000), "3D": (0x043000, 0x044000), "CL": (0x046000, 0x047000), "DEVCTL": (0x049000, 0x04A000),
    "EVENT": (0x04C000, 0x04D000), "LOG": (0x050000, 0x051000), "FWTRACE": (0x05D000, 0x05E000), "R36": (0x061000, 0x062000),
}
LOG2 = 0x070000           # 0x36000 bytes, ends 0xa6000


def fwaddr(off):
    return FW | off


def main() -> int:
    if len(sys.argv) not in (3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 16, 17, 18, 19):
        print(__doc__)
        return 2
    ldr, out = Path(sys.argv[1]), Path(sys.argv[2])
    cfg2f0 = int(sys.argv[3], 0) if len(sys.argv) >= 4 else 0
    windows = len(sys.argv) >= 5 and sys.argv[4] == "1"
    ptflags = int(sys.argv[5]) if len(sys.argv) >= 6 and sys.argv[5] in ("1", "2") else 0
    e234 = len(sys.argv) >= 7 and sys.argv[6] == "1"
    ctl20 = len(sys.argv) >= 8 and sys.argv[7] == "1"
    zpage = len(sys.argv) >= 9 and sys.argv[8] == "1"
    alias = len(sys.argv) >= 10 and sys.argv[9] == "1"
    inval = len(sys.argv) >= 11 and sys.argv[10] == "1"
    gov = len(sys.argv) >= 12 and sys.argv[11] == "1"
    stamp = len(sys.argv) >= 13 and sys.argv[12] == "1"
    job = len(sys.argv) >= 14 and sys.argv[13] == "1"
    payload = Path(sys.argv[14]) if len(sys.argv) >= 15 and sys.argv[14] != "-" else None
    j2file = Path(sys.argv[15]) if len(sys.argv) >= 16 else None
    extra_jobs = [Path(a) for a in sys.argv[16:]]   # request 40: jobs 2..4 (J2 files), header page + image page each at HDR + 0x2000 + (k-2)*0x2000
    out.mkdir(parents=True, mode=0o700)
    tool = Path(__file__).resolve().parent.parent / "tools" / "j81_meta_ldr_layout.py"
    tables, priv = out / "tables", out / "priv"
    subprocess.run([sys.executable, "-I", str(tool), str(ldr), "--tables", str(tables), "--private", str(priv), "--pc-phys", "0",
                    "--root-fw-addr", hex(fwaddr(ROOT)), "--state-fw-addr", hex(fwaddr(STATE))], check=True, stdout=subprocess.DEVNULL)
    fwbuf = (priv / "fw-buffer.bin").read_bytes()
    assert len(fwbuf) <= STATE - FWBUF and len(fwbuf) <= ROOT, "firmware buffer overlaps the root block"
    layout = {}
    for line in (tables / "buffer-layout.tsv").read_text().splitlines()[1:]:
        f = line.split("\t")
        layout[f[0]] = f
    coremem_fwaddr = int(layout["coremem"][6], 0)
    coremem_va = int(layout["coremem"][5], 0)
    coremem_size = int(layout["coremem"][4], 0)
    words = []
    for line in (tables / "fender-configram.tsv").read_text().splitlines()[1:]:
        words.append(int(line.split("\t")[1], 0))
    assert len(words) == 31 and words[-1] == 0xFFFF0000   # (INVAL inserts 2 words below)
    # indices of the BIF_CAT_BASE0 value words and of the final SOFT_RESET release entry
    cat_hi, cat_lo, rel_idx = 15, 17, 26
    assert words[cat_hi - 1] == 0x00FF1204 and words[cat_lo - 1] == 0x00FF1200 and words[rel_idx] == 0x00FF0104
    if inval:   # request 29 E3: BIF_CTRL_INVAL 0x12a0 <- 0xf (invalidate the MMU caches) in the ConfigRAM list before the SOFT_RESET release, so Fender replays it before META starts
        words[rel_idx:rel_idx] = [0x00FF12A0, 0xF]
        rel_idx += 2
    gfxfile = Path(os.environ["J81_GFX"]) if os.environ.get("J81_GFX") else None   # request 45: a .gfx payload (vdm_hex, prog_hex page images) -> GFX1 header page at HDR + 0x2000, VDM page at +0x3000, programs page at +0x4000
    assert gfxfile is None or not extra_jobs, "J81_GFX and extra compute jobs share the blob area"
    img = bytearray(max(BLOB_SIZE + 0x2000 * len(extra_jobs), HDR + 0x5000 if gfxfile else 0))
    struct.pack_into("<I", img, HDR + 60, 1 + len(extra_jobs))   # header word +60: number of jobs
    struct.pack_into("<I", img, HDR + 0x3f4, int(os.environ.get("J81_PADN", "0"), 0))   # h88: useqpad copy count (0 = 5)
    struct.pack_into("<I", img, HDR + 0x3f0, int(os.environ.get("J81_FLAGS", "0"), 0))   # h87 blob flags (module F3_FLAGS): bit 0 = useqpad (request 54)
    img[FWBUF:FWBUF + len(fwbuf)] = fwbuf

    def p32(base, off, v):
        struct.pack_into("<I", img, base + off, v & 0xFFFFFFFF)

    def p64(base, off, v):
        struct.pack_into("<Q", img, base + off, v)

    # root block (request 4 t2 sec. 3)
    ring_order = ["TA", "3D", "CL", "DEVCTL", "EVENT", "LOG", "FWTRACE", "R36"]
    for i, name in enumerate(ring_order):
        ctl, buf = RINGS[name]
        p32(ROOT, 8 * i, fwaddr(ctl))
        p32(ROOT, 8 * i + 4, fwaddr(buf))
    for off, blk in zip((0x64, 0x68, 0x6C, 0x70, 0x74), (BLK990, BLK8E0, BLK8C0, BLK938, BLK28)):
        p32(ROOT, off, fwaddr(blk))
    p32(ROOT, 0x44C, fwaddr(BLK84))
    p32(ROOT, 0x450, fwaddr(BLK218))
    p32(ROOT, 0x454, fwaddr(CONFIG))
    p32(ROOT, 0x458, fwaddr(BLK3F8))
    p32(ROOT, 0x45C, fwaddr(LOG2))
    p32(ROOT, 0x480, coremem_fwaddr)
    p64(ROOT, 0x484, coremem_va)
    p32(ROOT, 0x48C, coremem_size)
    # state block
    p32(STATE, 0x0, int(os.environ.get("J81_FWDEBUG", "0"), 0))   # request 52: debug flags, 1 = job records, 3 = + event records (ROOT +0x30 ring)
    p32(STATE, 0x24, 120)
    p32(STATE, 0x30, 1)           # inferred
    p32(STATE, 0x1044, fwaddr(BLK3F0))
    p32(STATE, 0x1048, fwaddr(BLK400))
    # config block
    for i, v in enumerate((0x500000000, 0x600000000, 0x100000000, 0x100000000, 0x300000000, 0x300000000)):  # GUESS: appendix truncated the low digits
        p64(CONFIG, 8 * i, v)
    for off, v in ((0x250, 1), (0x258, 1), (0x26C, 1), (0x270, 1), (0x274, 1), (0x288, 1), (0x2E4, 0x10), (0x2E8, 0x400), (0x2EC, 0x20), (0x30C, 7)):
        p32(CONFIG, off, v)
    p64(CONFIG, 0x300, 0xE1C0000000)
    p64(CONFIG, 0x2F0, cfg2f0)   # request 4: u64 from an LDR-stream record, 32-bit halves swapped (0x69008c); the host keeps only thread 1's (pc, sp)
    if windows:   # request 14 t2: {u64 phys, u32 fwaddr, u32 size}; partition 9 VA 0xe1c4200000 -> fwaddr 0xc42xxxxx; RGX (index 3) is never mapped (fwaddr 0)
        for i, (phys, fwa, size) in enumerate(((0x201E00000, 0xC4200000, 0x5000), (0x20E101000, 0xC4205000, 0x1000),
                                                (0x20E104000, 0xC4206000, 0x1000), (0x201000000, 0, 0x20000))):
            p64(CONFIG, 0x1C0 + 16 * i, phys)
            p32(CONFIG, 0x1C0 + 16 * i + 8, fwa)
            p32(CONFIG, 0x1C0 + 16 * i + 12, size)
    # +0x2f0 (LDR record), +0x30..+0x1b8, +0x290..: see request 14 t1 (left zero unless set above)
    if e234:
        # E2 (request 18 t3): perf-state table in config: +0x29c gpu-num-perf-states = 4, +0x2a0 perf-state-count = 16, +0x2a4.. 16 x u32 MHz
        p32(CONFIG, 0x29C, 4)
        p32(CONFIG, 0x2A0, 16)
        for i, mhz in enumerate((0, 365, 450, 500, 550, 182, 225, 250, 275) + (0,) * 7):
            p32(CONFIG, 0x2A4 + 4 * i, mhz)
        # E3: POLICY (0x938 block) minimum Apple's boot path writes (fw slot 0xa0): +0x10 = 1.0f, +0x28 = 0x1_00000001, +0x38 = 100, +0x6fc = +0x7cc = state count x 100; +0x8f8 (timestamp) is stamped by the module
        p32(BLK938, 0x10, 0x3F800000)
        p64(BLK938, 0x28, 0x100000001)
        p32(BLK938, 0x38, 100)
        p32(BLK938, 0x6FC, 400)
        p32(BLK938, 0x7CC, 400)
        # E4: hardware objects: YUV CSC buffer 0x8_00000000 (config +0x30), BRN44455 0x8_00004000, BorderColorTable 0x8_00008000 (config +0x1b8, kext data: left ZERO here), FenceBuffer 0x8_00010000 (config +0x2f8); fw +0x218 block = {BRN, fence}
        p64(CONFIG, 0x30, 0x800000000)
        p64(CONFIG, 0x1B8, 0x800008000)
        p64(CONFIG, 0x2F8, 0x800010000)
        p64(BLK218, 0, 0x800004000)
        p64(BLK218, 8, 0x800010000)
    if ctl20:   # request 21 N3: CONTROL (the POLICY block, fw slot 0xa0) +0x20 = 1, iOS's idle-power-off default (Orchard's never-park veto)
        p32(BLK938, 0x20, 1)
    if gov:   # Orchard A8/A9 notes (OrchardLinux/gpu PR 11, a8x/ORCHARD-NOTES-20261127.md sec. 3/4/7.3): governor pins that keep the firmware in the state the host powered it up in; q = start state 1, N = highest state 4
        p32(BLK938, 0x0C, 4)                       # POLICY +0x08 u64 = 0x4_00000000
        p32(BLK938, 0x688, 400); p32(BLK938, 0x68C, 400)   # 100 * N
        p32(BLK938, 0x6F0, 100); p32(BLK938, 0x6F4, 100)   # 100 * q
        p32(STATE, 0x1028, 3348)                   # the A9's power envelope in mW (J81's unknown)
        p32(STATE, 0x102C, 100); p32(STATE, 0x1040, 100)   # 100 * q
        p32(STATE, 0x1030, 400); p32(STATE, 0x1038, 400)   # 100 * N
    # list-head blocks: {0, self, 0, self+8} (two empty TAILQ heads), 0x8e0 also +0x778 = 0xffffffff
    for blk in (BLK990, BLK8E0, BLK8C0):
        p32(blk, 4, fwaddr(blk))
        p32(blk, 12, fwaddr(blk) + 8)
    p32(BLK8E0, 0x778, 0xFFFFFFFF)
    # header + ConfigRAM template
    ev_ctl, ev_buf = RINGS["EVENT"]
    struct.pack_into("<15I", img, HDR, 0x31413346, len(words), rel_idx, ev_ctl, ev_buf, HEAP_USED, cat_hi, cat_lo, 1 if windows else 0, ptflags, 1 if e234 else 0, (2 if stamp else 1) if e234 else 0, 1 if zpage else 0, 1 if alias else 0, 1 if job else 0)
    if payload is not None:   # J1 payload (request 32): text file with lines "stream_hex <hex>", "pds_hex <hex>", "pds_va 0x..", "w244 0x..", "cmask 0x.."; written into the header page at +0x400 (see module F3_PAYLOAD)
        kv = {}
        for line in payload.read_text().splitlines():
            line = line.split("#")[0].strip()
            if line:
                k, v = line.split(None, 1)
                kv[k] = v.strip()
        stream = bytes.fromhex(kv["stream_hex"].replace(" ", ""))
        pds = bytes.fromhex(kv["pds_hex"].replace(" ", ""))
        assert 0 < len(stream) <= 0x100 and 0 < len(pds) <= 0x300
        va = int(kv["pds_va"], 0)
        base = HDR + 0x400
        struct.pack_into("<IIIII", img, base, 0x4C50314A, len(stream), len(pds), int(kv["w244"], 0), int(kv.get("cmask", "0xff"), 0))
        struct.pack_into("<II", img, base + 0x14, va & 0xFFFFFFFF, va >> 32)
        img[base + 0x40:base + 0x40 + len(stream)] = stream
        img[base + 0x140:base + 0x140 + len(pds)] = pds
    for H, jf in (([(HDR, j2file)] if j2file is not None else []) + [(HDR + 0x2000 + 0x2000 * n, f) for n, f in enumerate(extra_jobs)]):   # J2 kernel job: job 1 at HDR, jobs 2..4 at the next header pages
        kv = {}
        for line in jf.read_text().splitlines():
            line = line.split("#")[0].strip()
            if line:
                k, v = line.split(None, 1)
                kv[k] = v.strip()
        stream = bytes.fromhex(kv["stream_hex"].replace(" ", ""))
        pds = bytes.fromhex(kv["pds_hex"].replace(" ", ""))
        usc = bytes.fromhex(kv.get("usc_hex", "").replace(" ", ""))
        assert 0 < len(stream) <= 0x80 and 0 < len(pds) <= 0x40 and len(usc) <= 0x1000
        base = H + 0x800
        struct.pack_into("<IIII", img, base, 0x4C50324A, len(stream), len(pds), len(usc))
        for off, key in ((0x10, "usc_va"), (0x18, "out_va"), (0x28, "pds_code_va"), (0x30, "pds_data_va")):
            v = int(kv[key], 0)
            struct.pack_into("<II", img, base + off, v & 0xFFFFFFFF, v >> 32)
        struct.pack_into("<I", img, base + 0x20, int(kv.get("out_init", "0xcafe0001"), 0))
        struct.pack_into("<II", img, base + 0x38, int(kv["w244"], 0), int(kv.get("cmask", "0xff"), 0))
        img[base + 0x40:base + 0x40 + len(stream)] = stream
        img[base + 0xc0:base + 0xc0 + len(pds)] = pds
        if len(usc) > 0x300:
            img[H + 0x1000:H + 0x1000 + len(usc)] = usc   # module F3_J2IMG
        else:
            img[base + 0x100:base + 0x100 + len(usc)] = usc
    if gfxfile is not None:
        gk = {}
        for line in gfxfile.read_text().splitlines():
            parts = line.split(None, 1)
            if len(parts) == 2:
                gk[parts[0]] = parts[1].strip()
        vdm = bytes.fromhex(gk["vdm_hex"].replace(" ", ""))
        prog = bytes.fromhex(gk["prog_hex"].replace(" ", ""))
        assert 0 < len(vdm) <= 0x1000 and 0 < len(prog) <= 0x1000
        struct.pack_into("<II", img, HDR + 0x2000, 0x31584647, 1)
        # header page parameters (module g1ta/g2fr/g2r): +8 rt_w, +0xc rt_h, +0x10 expected clear word, +0x14 target words, +0x18/+0x20/+0x28 scale[0..2] u64
        # (Orchard s8003_rt_derive: scale[0] = A/w | A/h << 32, scale[1] = B/w | B/h << 32, scale[2] = (f32(w) + 4<<23) | (f32(h) + 4<<23) << 32), +0x40 TA block 8 words (W+0x3a4),
        # +0x60 3D block 11 words (W+0x3a0), +0x90 count n, +0x98 n u64 (W+0x58 ..)
        rw, rh = int(gk.get("rt_w", "64")), int(gk.get("rt_h", "64"))
        ww, wh = int(gk.get("win_w", rw)), int(gk.get("win_h", rh))   # request 97 rank 4: a smaller window of the render (a 512 x 512 corner of 1536 x 2048): the PBE stride/clip and the checked word count follow the window, the scale words the render
        def f32bits(x):
            return struct.unpack("<I", struct.pack("<f", x))[0]
        fa = struct.unpack("<f", struct.pack("<I", 0x3e89309c))[0]
        fb = struct.unpack("<f", struct.pack("<I", 0x3fddb3d9))[0]
        sc0 = f32bits(fa / rw) | f32bits(fa / rh) << 32
        sc1 = f32bits(fb / rw) | f32bits(fb / rh) << 32
        sc2 = (f32bits(float(rw)) + (4 << 23)) | (f32bits(float(rh)) + (4 << 23)) << 32
        cr = [float(x) for x in gk.get("clear_rgba_f32", "1 0 0 1").split()]
        clr = sum((min(255, int(round(c * 255))) << (8 * i)) for i, c in enumerate(cr))
        struct.pack_into("<IIIIQQQ", img, HDR + 0x2008, rw, rh, clr, ww * wh, sc0, sc1, sc2)
        if "ext_sizes" in gk:   # module h121 (request 97): sizes that grow with the render size: +0x300 'EXT1', +0x304 3D W+0x38, +0x308 TPC bytes, +0x30c region-header bytes, +0x310 target bytes
            e = [int(x) for x in gk["ext_sizes"].split()]
            assert len(e) == 4
            struct.pack_into("<IIIII", img, HDR + 0x2300, 0x31545845, *e)
        for key, off, n, fmt in (("ta_block32_at_W+0x3a4", 0x40, 8, "<I"), ("td_block32_at_W+0x3a0", 0x60, 11, "<I")):
            ws = None
            for line in gfxfile.read_text().splitlines():
                parts = line.split()
                if parts and parts[0] == key:
                    ws = [int(x, 16) for x in parts[1:]]
            if ws is not None:
                assert len(ws) == n, (key, len(ws))
                for i, w in enumerate(ws):
                    struct.pack_into(fmt, img, HDR + 0x2000 + off + 4 * i, w)
                if key == "td_block32_at_W+0x3a0" and os.environ.get("J81_3D_DEFAULTS", "1") != "0":
                    # 2026-12-02 (batches PX, PG): the two words that make the A8X 3D render: W+0x3bc (EVENT_PIXEL_PDS_INFO, RGX 0x628) = 0x402 (this core counts the shared size at twice the documented unit; 0x202 stalls even the clear) and W+0x3c8 (RGX 0xfd8) = 4 (Apple's A8X value; 0 and 8 stall every non-empty tile). J81_3D_DEFAULTS=0 keeps the payload's own words.
                    struct.pack_into("<I", img, HDR + 0x2000 + off + 4 * 7, 0x402)
                    struct.pack_into("<I", img, HDR + 0x2000 + off + 4 * 10, 4)
        for line in gfxfile.read_text().splitlines():
            parts = line.split()
            if parts and parts[0] == "td_block64_at_W+0x58":
                ws = [int(x, 16) for x in parts[1:]]
                assert 0 < len(ws) <= 60
                struct.pack_into("<I", img, HDR + 0x2000 + 0x90, len(ws))
                for i, w in enumerate(ws):
                    struct.pack_into("<Q", img, HDR + 0x2000 + 0x98 + 8 * i, w)
                if os.environ.get("J81_RT_LINEAR", "0") == "1" and len(ws) > 33:
                    # 2026-12-02 (request 91, batch PH): a LINEAR render target. PBE REG_WORD0 (W+0x158) memlayout bits 32-33 = 0 and linestride (bits 34-49, 2-pixel units) = (w - 1) >> 1; REG_WORD1 (W+0x160) = maxclip: low dword h - 1, high dword w - 1. Without it the target is Morton-twiddled.
                    w0 = (ws[32] & 0xFFFFFFFF) | ((0x02000000 | (((ww - 1) >> 1) << 2)) << 32)
                    struct.pack_into("<Q", img, HDR + 0x2000 + 0x98 + 8 * 32, w0)
                    struct.pack_into("<Q", img, HDR + 0x2000 + 0x98 + 8 * 33, (wh - 1) | (ww - 1) << 32)
        img[HDR + 0x3000:HDR + 0x3000 + len(vdm)] = vdm
        img[HDR + 0x4000:HDR + 0x4000 + len(prog)] = prog
    for i, w in enumerate(words):
        struct.pack_into("<I", img, HDR + 0x40 + 4 * i, w)
    blob = out / "j81-f3a.blob"
    fd = blob.open("xb")
    fd.write(img)
    fd.close()
    blob.chmod(0o600)
    s = sum(struct.unpack_from("<I", img, i)[0] for i in range(0, HEAP_USED, 4)) & 0xFFFFFFFF
    print(f"blob {blob} {len(img):#x} bytes sha256 {hashlib.sha256(img).hexdigest()}")
    print(f"heap checksum (u32 sum over 0..{HEAP_USED:#x}) {s:08x}   [module status f3=...,s{s:08x} must match]")
    print(f"ev_ctl {ev_ctl:#x} ev_buf {ev_buf:#x} root fwaddr {fwaddr(ROOT):#x} state fwaddr {fwaddr(STATE):#x} nwords {len(words)} rel_idx {rel_idx}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
