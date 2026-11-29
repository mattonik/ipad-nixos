#!/usr/bin/env python3
"""Draw the GPU-computed Mandelbrot tile (32x32 iteration counts read back by the j81 multi-shot run) on the iPad console framebuffer.
usage: draw_mandel_fb.py LOGDIR   (LOGDIR/console.log of a run that read the mandel32 output page with f3j2q: 1024 words mKg=...)
Renders a 1536x2048 xrgb8888 frame on the host (black background, tile scaled 16x, centred) and writes it with `cat > /dev/fb0` over ssh, so the
console layer's shadow buffer holds it too (a direct write to the physical framebuffer is overwritten by the next console flush).
The words come from the GPU job; nothing is computed on the host except the colours and scaling."""
import re, subprocess, sys
from pathlib import Path

log = Path(sys.argv[1], "console.log").read_text(errors="replace").splitlines()
words = []
for l in log:
    if l.startswith("stage=after-write-f3j2q"):
        m = re.search(r" mKg=([0-9a-f,]+)", l)
        if m:
            words += [int(x, 16) for x in m.group(1).split(",")]
words = words[:1024]
assert len(words) == 1024, f"need 1024 words, got {len(words)}"
W, H, S = 1536, 2048, 16
x0, y0 = (W - 32 * S) // 2, (H - 32 * S) // 2


def colour(v):
    if v >= 32:
        return b"\x00\x00\x00\x00"                      # inside the set: black
    t = v / 32.0                                        # outside: blue -> cyan -> yellow -> red by iteration count
    r = int(255 * min(1, max(0, 3 * t - 1.0)))
    g = int(255 * min(1, max(0, 3 * t if t < 0.5 else 2 - 2.5 * t + 0.25)))
    b = int(255 * min(1, 0.35 + 2.2 * t if t < 0.4 else max(0, 1.7 - 3 * t)))
    return bytes((b, g, r, 0xff))


frame = bytearray(W * H * 4)
for i in range(0, len(frame), 4):
    frame[i + 3] = 0xff
for ty in range(32):
    row = b"".join(colour(words[ty * 32 + tx]) * S for tx in range(32))
    for sy in range(S):
        off = ((y0 + ty * S + sy) * W + x0) * 4
        frame[off:off + len(row)] = row
Path("/tmp/mandel-frame.raw").write_bytes(frame)
key = Path(__file__).resolve().parent.parent / "artifacts/live/ssh/ipad_ed25519"
subprocess.run(["ssh", "-i", str(key), "-o", "StrictHostKeyChecking=no", "-o", "UserKnownHostsFile=/dev/null", "root@172.16.42.1",
                "cat > /dev/fb0"], stdin=open("/tmp/mandel-frame.raw", "rb"), check=True, stderr=subprocess.DEVNULL)
print("drawn", len(frame), "bytes; tile at", x0, y0, "scale", S, "min/max iteration", min(words), max(words))
