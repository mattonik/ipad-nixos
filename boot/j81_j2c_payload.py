#!/usr/bin/env python3
"""Write the J2c payload file (store kernel, request 34) for boot/j81_f3a_build.py's 16th argument.

usage: j81_j2c_payload.py OUT_FILE [IMM=0xcafe0001] [ENTRY_OUT_VA=0x203000] [VARIANT]   (VARIANT: loop = the kernel record runs the jump-to-self kernel (the job must never finish), fixed = store through an address built from immediates (r0:r1 = ENTRY_OUT_VA, no common-store moves), shared = store-kernel record K1 |= 2 (usc_common_shared), common = its K0 usc_common = 1 (0x42106), both = both; ENTRY_OUT_VA = the address the kernel stores to; the readback page stays at 0x203000, so an unmapped value such as 0x700000000 makes the store fault visibly)

Pipeline heap image (0x2c0 bytes at VA 0x3_00000000, offsets relative to the PDS exec base / USC code base):
  +0x040 A8 store kernel (0x82 bytes, request 34 t2: captured prologue/store/padding, derived moves)   +0x100 store PDS data {0x40,0x10,0x80000000,0}   +0x120 store PDS code (c2c00002 d3000000 f0024001 fc000002 d3000000)
  +0x140 binding DMA data {entry, entry+8, 0x10000002, 0x90004001}   +0x180 binding DMA code (f0040000 f4060100 d3000000)   +0x1a0 argument entry {u64 output VA, 0x00010001}
  +0x1c0 empty USC kernel (66 bytes)   +0x240 end-of-pass data {0x1c0,0x10,0,0}   +0x260 code (c2c00002 d3000000 fc000002 d3000000)   +0x280 fence data (zero)   +0x2a0 code (c2c00002 d3000000 f0000005 d3000000)
CDM stream (request 34 t4): binding DMA record, store kernel record, end-of-pass empty USC task (K0 4, K1|0xa), fenced DOUTC task (K0 7, K1|0x4), terminate.
The output page is pre-filled with 0xdead0001 so a stored 0xcafe0001 is distinguishable (the module writes out_init at out+0 and out+4).
"""
import struct
import sys

HEAP_VA = 0x300000000
OUT_VA = 0x203000
def mov_imm(dst, imm):
    """OrchardLinux/gpu tools/a10/tools/isa/g9p.py mov_imm, transcribed (public, MIT): dst = imm (32-bit form when imm >= 0x10000)."""
    imm &= 0xffffffff
    w0 = 0x0198 | ((imm >> 9) & 1) << 13
    w2 = 0x0101 | (imm & 0x3f) << 1
    w3 = (0x0120 | ((imm >> 6) & 7) << 1 | ((imm >> 10) & 1) << 4 | ((imm >> 14) & 1) << 6 |
          ((imm >> 15) & 1) << 7 | ((imm >> 11) & 7) << 12)
    words = [w0, 0x0300 | 2 * dst, w2, w3]
    if imm >> 16:
        words[3] |= 1 | ((imm >> 24) & 1) << 15
        words.append(0x0100 | ((imm >> 16) & 0xff) | ((imm >> 25) & 0x7f) << 9)
    return words + [0x0154, 0x0038]


def store_kernel(imm):
    """A8 store kernel, request 34 t2 (prologue, push_init(3), r0/r1 = common dwords 0/1, r2 = imm, branch, store r2 -> [r0:r1], pop, jump, 0xc000 padding, 0x8000 at +0x80)."""
    hw = [0x1181, 0x8189, 0x4100, 0xacb7,
          0x01c8, 0x0306, 0x0101, 0x0120, 0x46d1,
          0x0198, 0x0300, 0x0181, 0x4100, 0x0154, 0x0038,
          0x0198, 0x0302, 0x0185, 0x4100, 0x0154, 0x0038]
    hw += mov_imm(2, imm)
    hw += [0x0900, 0x010e, 0x0000,
           0x2510, 0x0504, 0x8100, 0x4020,
           0x21c8, 0x0306, 0x018c, 0x46d2,
           0x0100, 0x0132, 0x0000]
    hw += [0xC000] * 22 + [0x8000]
    return b"".join(struct.pack("<H", x) for x in hw)


def loop_kernel():
    return struct.pack("<3H", 0x0100, 0x0100, 0) + struct.pack("<H", 0xC000) * 29 + struct.pack("<H", 0x8000)


def fixed_store_kernel(imm, addr):
    """Request 35 t3b: prologue (still needs common dword 2 = 0x00010001), r0:r1 = addr from immediates, r2 = imm, A8 store; padding to 0x80, end word."""
    hw = [0x1181, 0x8189, 0x4100, 0xacb7, 0x01c8, 0x0306, 0x0101, 0x0120, 0x46d1]
    hw += mov_imm(0, addr & 0xffffffff) + mov_imm(1, addr >> 32) + mov_imm(2, imm)
    hw += [0x0900, 0x010e, 0x0000, 0x2510, 0x0504, 0x8100, 0x4020, 0x21c8, 0x0306, 0x018c, 0x46d2]
    jump = 2 * len(hw)
    hw += [0x0100, 0x0100 | (0x80 - jump) & 0xfe | (0x80 - jump) >> 8 & 1, 0x0000]
    hw += [0xC000] * ((0x80 - 2 * len(hw)) // 2) + [0x8000]
    return b"".join(struct.pack("<H", x) for x in hw)


def empty_kernel():
    k = bytearray(66)
    k[0:6] = struct.pack("<HHH", 0x0100, 0x0140, 0)
    for i in range(3, 32):
        struct.pack_into("<H", k, 2 * i, 0xC000)
    struct.pack_into("<H", k, 64, 0x8000)
    return bytes(k)


def main():
    out = sys.argv[1]
    imm = int(sys.argv[2], 0) if len(sys.argv) > 2 else 0xCAFE0001
    entry_out = int(sys.argv[3], 0) if len(sys.argv) > 3 else OUT_VA
    var = sys.argv[4] if len(sys.argv) > 4 else ""
    k1s = 0x2 if var in ("shared", "both") else 0
    k0s = 0x00042106 if var in ("common", "both") else 0x00002106
    img = bytearray(0x2C0)
    sk = loop_kernel() if var == "loop" else fixed_store_kernel(imm, entry_out) if var == "fixed" else store_kernel(imm)
    assert len(sk) == (0x82 if var != "loop" else 66), len(sk)
    img[0x40:0x40 + len(sk)] = sk
    struct.pack_into("<IIII", img, 0x100, 0x40, 0x10, 0x80000000, 0)
    struct.pack_into("<IIIII", img, 0x120, 0xC2C00002, 0xD3000000, 0xF0024001, 0xFC000002, 0xD3000000)
    entry = HEAP_VA + 0x1A0
    struct.pack_into("<QQIIII", img, 0x140, entry, entry + 8, 0x10000002, 0, 0x90004001, 0)   # request 35: the A8 DOUT names its control word dword in bits 16-23 (f0040000 -> dword 4, f4060100 -> dword 6)
    struct.pack_into("<III", img, 0x180, 0xF0040000, 0xF4060100, 0xD3000000)
    struct.pack_into("<QI", img, 0x1A0, entry_out, 0x00010001)
    img[0x1C0:0x1C0 + 66] = empty_kernel()
    struct.pack_into("<IIII", img, 0x240, 0x1C0, 0x10, 0, 0)
    struct.pack_into("<IIII", img, 0x260, 0xC2C00002, 0xD3000000, 0xFC000002, 0xD3000000)
    struct.pack_into("<IIII", img, 0x2A0, 0xC2C00002, 0xD3000000, 0xF0000005, 0xD3000000)
    rec = lambda k0, k1, k2: [k0, k1, k2, 0, 0, 0, 0x40000000]
    words = rec(0x00040008, 0x140 | 0x2, 0x180) + rec(k0s, 0x100 | k1s, 0x120) + rec(0x00000004, 0x240 | 0xA, 0x260) + rec(0x00000007, 0x280 | 0x4, 0x2A0) + [0x80000000]
    stream = b"".join(struct.pack("<I", w) for w in words)
    assert len(stream) <= 0x80
    lines = [f"stream_hex {stream.hex()}", "pds_hex 000000d3", f"usc_hex {bytes(img).hex()}", f"usc_va {HEAP_VA:#x}", f"out_va {OUT_VA:#x}",
             "out_init 0xdead0001", "pds_code_va 0x201000", "pds_data_va 0x201000", "w244 0x00900004", "cmask 0xff"]
    with open(out, "x") as f:
        f.write("\n".join(lines) + "\n")


main()
