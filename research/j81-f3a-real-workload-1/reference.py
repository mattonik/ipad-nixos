#!/usr/bin/env python3
"""Request 40: independent references for the demo kernels (plain math, no shared code with the generator).

usage: reference.py check PAYLOAD_DIR     compare every demo's .expect with this reference
       reference.py mandel OUT.pgm        write the 32x32 tile as a greyscale PGM (from the reference)
       reference.py show WORDS_FILE       ASCII view of a 32x32 tile read back from the iPad (one hex word per line)
"""
import struct
import sys

M = 0xFFFFFFFF
SENT = 0xDEAD0001


def a_in(k):
    return (0x10008000 + k) & M


def b_in(k):
    return (0x01008000 + 0x100 * k) & M


def saxpy(n=256, a=47):
    return [(a * a_in(k) + b_in(k)) & M for k in range(n)]


def matmul():
    A = [[((i * 5 + k * 3) % 13) - 6 for k in range(16)] for i in range(16)]
    B = [[((k * 7 + j * 11) % 17) - 8 for j in range(16)] for k in range(16)]
    return [sum(A[i][k] * B[k][j] for k in range(16)) & M for i in range(16) for j in range(16)]


def mandel(maxit=32):
    """Exact model of the kernel: z' = z^2 + c in Q12 with floor shifts; escape when floor(zr^2) + floor(zi^2) >= 4.0."""
    out = []
    for py in range(32):
        for px in range(32):
            cr, ci = -8192 + 320 * px, -5120 + 320 * py
            zr = zi = 0
            it = 0
            while it < maxit:
                zr2, zi2 = (zr * zr) >> 12, (zi * zi) >> 12
                if zr2 + zi2 >= 4 << 12:
                    break
                zi = ((2 * zr * zi) >> 12) + ci
                zr = zr2 - zi2 + cr
                it += 1
            out.append(it)
    return out


def forms():
    v = []
    for k in range(7):
        for j in range(32):
            x = (j - 16) * 0x1234
            v.append([((j + 0x101) * 0x01000193) & M, ((0xF0000000 + 256 * j) & M) >> 12, (x >> 12) & M, (x >> 12) & M,
                      0x1111 if j - 16 < 0 else 0x2222, min((j * 0x9E3779B9) & M, 0x80000000),
                      0x3333 if j - 16 < 0 else 0x4444][k])
    return v


def expect_words(path):
    for line in open(path):
        if line.startswith('expect_hex'):
            b = bytes.fromhex(line.split()[1])
            return list(struct.unpack(f'<{len(b) // 4}I', b))


def check(d):
    ok = True
    for name, ref in (('saxpy256', saxpy()), ('matmul16', matmul()), ('mandel32', mandel()), ('forms32', forms())):
        exp = expect_words(f'{d}/{name}.payload.expect')
        same = exp[:len(ref)] == ref and all(w == SENT for w in exp[len(ref):])
        print(name, 'reference == .expect' if same else 'MISMATCH', len(ref), 'words')
        ok &= same
    return ok


def main():
    if sys.argv[1] == 'check':
        sys.exit(0 if check(sys.argv[2]) else 1)
    if sys.argv[1] == 'mandel':
        it = mandel()
        with open(sys.argv[2], 'wb') as f:
            f.write(b'P5 32 32 255\n' + bytes(255 if v == 32 else v * 8 for v in it))
    if sys.argv[1] == 'show':
        w = [int(x, 16) for x in open(sys.argv[2]).read().split()][:1024]
        ramp = ' .:-=+*#%@'
        for y in range(32):
            print(''.join('@' if v >= 32 else ramp[min(9, v * 9 // 32)] for v in w[32 * y:32 * y + 32]))


if __name__ == '__main__':
    main()
