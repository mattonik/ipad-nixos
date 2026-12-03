#!/usr/bin/env python3
"""Pack one of our J81 compute library jobs (research/.../j81_kernel_library.py payload files) into an A8RPLAY1 replay file for Orchard's static runner (`a8-gpu-drm compute FILE.rpl`, examples/ipod-gpu-drm).

usage: gen_j81_compute_rpl.py PAYLOAD OUT.rpl [EXPECT_WORDS]

PAYLOAD is a library payload (stream_hex, usc_hex = the 0x1000-byte image that the module maps at the PDS heap base 0x3_00000000, out_va, ...). The kernel (powervr, patch 12a) takes the compute job through the DRM render node; this tool builds what userspace would send:
  BO 0 command stream  VA 0x1_00100000  (the CDM control stream; its last word is the terminate word)
  BO 1 heap image      VA 0x3_00000000  (USC kernel, PDS data/code, argument table; the output VA in the argument table is relocated from the module's 0x203000 to 0x1_00116000; a PDS HALT at +0x20 is the end-of-job PDS program)
  BO 2 output          VA 0x1_00116000  (sentinel 0xdead0001 x 1024)
  BO 3 context state   VA 0x1_00120000  (0x8000 zero bytes: state buffers at +4 i, the tail at +0x6020)
  JOB compute: the Rogue compute command stream (main: tpu_border, cdm_ctrl_stream_base, cdm_context_state_base_addr, cdm_resume_pds1) + the Apple G5P extension (state[4], tail, terminate, pds_store/resume/terminate, config[2], pds_store1/resume1), encoded as pvr_stream.c reads it.
  STORE check: EXPECT_WORDS dwords (default 1) at the output equal the kernel's first value (store1: 0xcafe0001).
Record format: see gen-replay.py of examples/ipod-gpu-drm."""
import struct, sys

STREAM_VA, HEAP_VA, OUT_VA, STATE_VA = 0x100100000, 0x300000000, 0x100116000, 0x100120000
OLD_OUT = 0x203000
SENTINEL = 0xdead0001

def rec(t, payload):
    return struct.pack("<II", t, len(payload)) + payload

def page(b):
    return b + bytes(4096 - len(b))

def main():
    src, dst = sys.argv[1], sys.argv[2]
    grad = "--grad" in sys.argv   # the gradient demo (blgrad): a 1536 x 2048 x 4 B output BO at 0x1_00400000, counts check (63 words 0x80 = the pixels with red 0 and green 0, no zero word)
    nexp = int(sys.argv[3]) if len(sys.argv) > 3 and not sys.argv[3].startswith("--") else 1
    global OUT_VA
    if grad:
        OUT_VA = 0x100400000
    kv = {}
    for l in open(src).read().splitlines():
        l = l.split("#")[0].strip()
        if l:
            k, v = l.split(None, 1)
            kv[k] = v.strip()
    stream = bytes.fromhex(kv["stream_hex"])
    img = bytearray(bytes.fromhex(kv["usc_hex"]))
    assert len(img) == 0x1000 and len(stream) <= 0x1000 and len(stream) % 4 == 0
    assert int(kv["out_va"], 0) == OLD_OUT and int(kv["usc_va"], 0) == HEAP_VA
    for i in range(8):                                  # the argument table: u64 buffer VAs (+0x240)
        v = struct.unpack_from("<Q", img, 0x240 + 8 * i)[0]
        if v in (OLD_OUT, OLD_OUT + 0x800):
            struct.pack_into("<Q", img, 0x240 + 8 * i, OUT_VA + (v - OLD_OUT))
    assert img[0x20:0x40] == bytes(0x20), "the PDS HALT slot at +0x20 is not free"
    struct.pack_into("<I", img, 0x20, 0x000000d3)       # PDS HALT
    pds = 0x20 | (0x20 << 32)
    first = 0 if grad else struct.unpack_from("<I", bytes.fromhex(open(src + ".expect").read().split("expect_hex")[1].split()[0]), 0)[0]
    # the command stream as pvr_stream.c reads it (u32 main length, u32 pad, main fields, ext header, ext fields; natural alignment)
    cmd = struct.pack("<IIQQQI", 36, 0, 0, STREAM_VA, STATE_VA, 0)
    assert len(cmd) == 36
    cmd += struct.pack("<I", (1 << 29) | 1)             # ext header: type COMPUTE_G5P (1), REGS (bit 0), no continuation
    cmd += struct.pack("<4Q", *[STATE_VA + 4 * i for i in range(4)])
    cmd += struct.pack("<5Q", STATE_VA + 0x6020, STREAM_VA + len(stream) - 4, pds, pds, pds)
    cmd += struct.pack("<2I", 0x40200003, 0) + struct.pack("<II", 0, 0)
    assert len(cmd) == 128, len(cmd)
    out = [b"A8RPLAY1" + struct.pack("<I", 1), rec(10, ("%s on the A8X (gen_j81_compute_rpl.py)" % src.split("/")[-1]).encode())]
    for idx, (va, size, data) in enumerate(((STREAM_VA, 0x1000, stream), (HEAP_VA, 0x1000, bytes(img)),
                                            (OUT_VA, 1536 * 2048 * 4 if grad else 0x1000, None if grad else struct.pack("<1024I", *([SENTINEL] * 1024))), (STATE_VA, 0x8000, None))):
        out.append(rec(1, struct.pack("<IIQ", idx, 0, size)))
        out.append(rec(2, struct.pack("<IIQQ", idx, 0, va, size)))
        if data is not None:
            out.append(rec(3, struct.pack("<IIQ", idx, 0, 0) + page(data)))
    out.append(rec(6, struct.pack("<I", 1)))            # DRM_PVR_CTX_TYPE_COMPUTE
    out.append(rec(7, struct.pack("<IIII", 2, 0, 0, 0) + cmd))   # DRM_PVR_JOB_TYPE_COMPUTE, no flags
    if grad:
        out.append(rec(13, struct.pack("<QIIIII", OUT_VA, 1536 * 2048, 0x80, 63, 0, 0)))   # RPL_CHECK_COUNTS
    else:
        out.append(rec(8, struct.pack("<QII", OUT_VA, nexp, first)))
    open(dst, "wb").write(b"".join(out))
    print("%s: stream %d B, command %d B, expects %d dword(s) of %#x at %#x" % (dst, len(stream), len(cmd), nexp, first, OUT_VA))

main()
