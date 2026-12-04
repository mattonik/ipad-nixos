#!/usr/bin/env python3
"""A rotating textured, depth-tested cube for the J81 replay generator (2026-12-04), built only from proven pieces:
the UBO vertex fetch of request 106's A2 program (stride 32 B here: x, y, z, u, v + pad, one more load for z), the T2 nearest-sampling pixel shader, the depth test of request 105 (ISPA 0x00120f00), a 36-vertex index count (VDM +0x064). The CPU does the 3D rotation and the perspective divide (w = 1, so the texture is affinely interpolated) and writes one 1152-byte vertex table per frame."""
import importlib.util, math, struct
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location("kl", ROOT / "research/2026-11-28-j81-request48-cutoff-result/j81_kernel_library.py")
kl = importlib.util.module_from_spec(spec); spec.loader.exec_module(kl)
UBO_LO = 0x00204000
def b(w): return b"".join(struct.pack("<H", x) for x in w)
def vout(slot, reg, last=False):
    if slot == 0 and not last:
        return bytes([0x1e, 0x15, 2 * reg, 0x00])
    return bytes([0x5e if last else 0x1e, 0x15, 2 * reg, 0xc1 if last else 0x01, slot, 0x00])
W = b(kl.WAIT)
def LD(reg): return b(kl.mem(False, kl.U32, reg, 2)) + W
def ADD4(): return b(kl.add_imm(2, 2, 4))
def vertex_program(at=0x500, mask=None):
    c = (b(kl.mov_imm(1, mask)) + b(kl.alu2(kl.AND, 2, 0, 1)) + b(kl.shift_imm(2, 2, 5)) if mask else b(kl.shift_imm(2, 0, 5))) + b(kl.mov_imm(1, UBO_LO)) + b(kl.alu2(kl.IADD, 2, 2, 1)) + b(kl.mov_imm(3, 1))   # r2 = UBO + 32 i
    c += LD(4) + ADD4() + LD(5) + ADD4() + LD(6) + ADD4() + LD(1) + ADD4() + LD(0)                                  # x y z u v
    c += b(kl.mov_imm(7, 0x3f800000))
    c += vout(0, 4) + vout(1, 5) + vout(2, 6) + vout(3, 7) + vout(4, 1) + vout(5, 0) + vout(6, 7) + vout(7, 7, True)
    end = (at + len(c) + 2 + 63) // 64 * 64
    c += bytes([0x00, 0xc0]) * ((end - at - len(c)) // 2) + bytes([0x00, 0x80])
    assert at + len(c) <= 0x640, hex(at + len(c))
    return c
FACES = [((1, 0, 0), (0, 1, 0), (0, 0, 1)), ((-1, 0, 0), (0, 0, 1), (0, 1, 0)), ((0, 1, 0), (0, 0, 1), (1, 0, 0)),
         ((0, -1, 0), (1, 0, 0), (0, 0, 1)), ((0, 0, 1), (1, 0, 0), (0, 1, 0)), ((0, 0, -1), (0, 1, 0), (1, 0, 0))]
def corners(s):
    tris = []
    for n, a, bb in FACES:
        q = [tuple(s * (n[i] + (2 * u - 1) * a[i] + (2 * v - 1) * bb[i]) for i in range(3)) + (u, v) for (u, v) in ((0, 0), (1, 0), (1, 1), (0, 1))]
        tris += [q[0], q[1], q[2], q[0], q[2], q[3]]
    return tris   # 36 vertices
def frame(k, nf, w, h, s=0.8):
    sx, sy = w / 2.0, h / 2.0
    F = 1.55 * min(sx, sy)
    ay, ax = 2 * math.pi * k / nf, 2 * math.pi * k / nf * 0.5 + 0.4
    out = b""
    for (x, y, z, u, v) in corners(s):
        x, z = x * math.cos(ay) + z * math.sin(ay), -x * math.sin(ay) + z * math.cos(ay)
        y, z = y * math.cos(ax) - z * math.sin(ax), y * math.sin(ax) + z * math.cos(ax)
        Z = z + 4.0
        zn = min(0.98, max(0.02, (Z - 2.2) / 3.6))
        out += struct.pack("<8f", F * x / Z / sx, F * y / Z / sy, zn, u, v, 0, 0, 0)
    assert len(out) == 1152
    return out

def stress_vertices(ntri, seed=1):
    """ntri random small textured triangles at random depths (NDC), 32 B per vertex: the hardening stress scene."""
    import random
    r = random.Random(seed)
    out = b""
    for _ in range(ntri):
        cx, cy, sz, z = r.uniform(-0.85, 0.85), r.uniform(-0.85, 0.85), r.uniform(0.04, 0.25), r.uniform(0.05, 0.95)
        for (dx, dy, u, v) in ((0, 0, 0, 0), (1, 0, 1, 0), (0, 1, 0, 1)):
            out += struct.pack("<8f", cx + dx * sz, cy + dy * sz, z, u, v, 0, 0, 0)
    return out
