#!/usr/bin/env python3
"""Write a J2 payload file (input of boot/j81_f3a_build.py's 16th argument) for one bisect boot of request 33 t4.

usage: j81_j2_payloads.py VARIANT OUT_FILE      VARIANT = j2a | j2aneg | j2b

Layout of the 0x200-byte pipeline heap image mapped at HEAP_VA (default 0x3_00000000, offsets relative to the PDS exec base / USC code base):
  +0x040 USC empty kernel (66 bytes)   +0x100 kernel PDS data   +0x120 kernel PDS code (f4000002 d3000000)
  +0x140 binding-DMA data (32 bytes)   +0x180 binding-DMA code (f0040000 f4060100 d3000000)   +0x1a0 argument entry {u64 output VA, 0x00010001}
Words and records: Orchard's public A8 iPadOS capture (research request 33, t1/t2). The HALT in the PDS page at 0x201000 stays the terminate / context-store program (as J1).
"""
import struct
import sys

HEAP_VA = 0x300000000
OUT_VA = 0x203000
UNMAPPED = 0x700000000


def heap_image(src0):
    img = bytearray(0x200)
    kern = bytearray(66)
    kern[0:6] = struct.pack("<HHH", 0x0100, 0x0140, 0)
    for i in range(3, 32):
        struct.pack_into("<H", kern, 2 * i, 0xC000)
    struct.pack_into("<H", kern, 64, 0x8000)
    img[0x40:0x40 + 66] = kern
    struct.pack_into("<IIII", img, 0x100, 0x40, 0x10, 0, 0)
    struct.pack_into("<II", img, 0x120, 0xF4000002, 0xD3000000)
    struct.pack_into("<QQII", img, 0x140, src0, src0 + 8, 0x10000002, 0x90004001)
    struct.pack_into("<III", img, 0x180, 0xF0040000, 0xF4060100, 0xD3000000)
    struct.pack_into("<QI", img, 0x1A0, OUT_VA, 0x00010001)
    return bytes(img)


def main():
    var, out = sys.argv[1], sys.argv[2]
    entry = HEAP_VA + 0x1A0
    if var == "j2a":
        words = [0x00040008, 0x142 | 0x0, 0x180, 0, 0, 0, 0x40000000, 0x80000000]
        img = heap_image(entry)
    elif var == "j2aneg":
        words = [0x00040008, 0x142, 0x180, 0, 0, 0, 0x40000000, 0x80000000]
        img = heap_image(UNMAPPED)
    elif var == "j2b":
        words = [0x00002106, 0x100, 0x120, 0, 0, 0, 0x40000000, 0x80000000]
        img = heap_image(entry)
    else:
        raise SystemExit("unknown variant")
    # K1 for the binding DMA is the PDS data offset (0x140) with bit 1 (usc_common_shared) set -> 0x142
    stream = b"".join(struct.pack("<I", w) for w in words)
    lines = [
        f"stream_hex {stream.hex()}",
        "pds_hex 000000d3",
        f"usc_hex {img.hex()}",
        f"usc_va {HEAP_VA:#x}",
        f"out_va {OUT_VA:#x}",
        "out_init 0xcafe0001",
        "pds_code_va 0x201000",
        "pds_data_va 0x201000",
        "w244 0x00900004",
        "cmask 0xff",
    ]
    with open(out, "x") as f:
        f.write("\n".join(lines) + "\n")


main()
