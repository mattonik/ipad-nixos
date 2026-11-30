#!/usr/bin/env python3
"""Show GPU results on the iPad's own screen, below the dashboard (boot/gpu-dashboard.sh keeps the top 35 text rows; images go from y = 1152).
usage: gpu_show.py LOGDIR [--scale 6] [--dry OUT.ppm] [--marks N]
Draws the 32x32 render target (word 'mK|' of the g2tgt steps) of every 3D shot of a `v`-kind run of boot/j81_multishot_run.sh, left to right, labelled by shot number
with a white border. Target words: 0xdead0001 = never written (shown as a dark hatch), anything else = RGBA8888 as the clear packs it (red clear = 0xff0000ff).
Debug marks (the module's breadcrumb squares) are a separate layer: N white 32x32 squares in their own band below the targets (y = 1152 + target height + 24), drawn through /dev/fb0 as well, so the dashboard and fbcon cannot overwrite them (the module's own physical-framebuffer crumbs are still written for hang cases). N = --marks, else crumb_last from /sys/devices/j81-gpu/status on the iPad.
Images are written with dd through /dev/fb0 (the console layer's shadow buffer keeps them; a direct write to the physical framebuffer is overwritten)."""
import argparse, re, subprocess, sys
from pathlib import Path

ap = argparse.ArgumentParser()
ap.add_argument("logdir")
ap.add_argument("--scale", type=int, default=6)
ap.add_argument("--dry")
ap.add_argument("--marks", type=int, default=None)
ap.add_argument("--marks-only", action="store_true", help="draw only the marks layer (works without a v-kind log)")
a = ap.parse_args()
log = Path(a.logdir, "console.log").read_text(errors="replace").splitlines()
parts, cur = [], []
for l in log:
    if l.startswith("stage=after-write-f3rearm"):
        parts.append(cur); cur = []
    cur.append(l)
parts.append(cur)
shots = []
for p in parts:
    w = []
    for l in p:
        if l.startswith("stage=after-write-g2tgt"):
            m = re.search(r" mK\|=([0-9a-f,]+)", l)
            if m: w += [int(x, 16) for x in m.group(1).split(",")]
    if len(w) >= 1024:
        shots.append(w[:1024])
if not shots and not a.marks_only:
    sys.exit("no g2tgt words in the log (run a `v`-kind shot)")
S, GAP, X0, Y0 = a.scale, 24, 64, 1152
SQ, SQGAP, MAXM = 32, 8, 8
W = 1536
tile = 32 * S
img_w = max(len(shots) * (tile + GAP), MAXM * (SQ + SQGAP) + SQGAP)
img_w = ((img_w + 63) // 64) * 64                 # width multiple of 64 pixels = 256 bytes per row (dd block)
H = tile + 16
img = bytearray(img_w * H * 4)
for i in range(0, len(img), 4):
    img[i + 3] = 0xff
def put(x, y, b, g, r):
    o = (y * img_w + x) * 4
    img[o:o + 3] = bytes((b, g, r))
for n, words in enumerate(shots):
    ox = n * (tile + GAP) + 4
    for ty in range(32):
        for tx in range(32):
            wv = words[ty * 32 + tx]
            for sy in range(S):
                for sx in range(S):
                    x, y = ox + tx * S + sx, 8 + ty * S + sy
                    if wv == 0xdead0001:
                        c = 0x30 if ((x + y) // 6) % 2 else 0x18
                        put(x, y, c, c, c)
                    else:
                        put(x, y, (wv >> 16) & 255, (wv >> 8) & 255, wv & 255)
    for t in range(tile + 2):                       # white border
        for (x, y) in ((ox - 1 + t, 7), (ox - 1 + t, 8 + tile), (ox - 1, 7 + t), (ox + tile, 7 + t)):
            if 0 <= x < img_w and 0 <= y < H:
                put(x, y, 255, 255, 255)
if a.dry:
    with open(a.dry, "wb") as f:
        f.write(b"P6 %d %d 255\n" % (img_w, H))
        for i in range(0, len(img), 4):
            f.write(bytes((img[i + 2], img[i + 1], img[i])))
    print("wrote", a.dry, img_w, H, len(shots), "shots")
    sys.exit(0)
assert X0 + img_w <= W
Path("/tmp/gpu-show.raw").write_bytes(img)
key = Path(__file__).resolve().parent.parent / "artifacts/live/ssh/ipad_ed25519"
ssh = ["ssh", "-i", str(key), "-o", "StrictHostKeyChecking=no", "-o", "UserKnownHostsFile=/dev/null", "root@172.16.42.1"]
if shots:
    subprocess.run(ssh + ["cat > /tmp/gpu-show.raw"], stdin=open("/tmp/gpu-show.raw", "rb"), check=True, stderr=subprocess.DEVNULL)
rowb = img_w * 4
script = (f"y=0; while [ $y -lt {H} ]; do dd if=/tmp/gpu-show.raw of=/dev/fb0 bs=256 skip=$((y*{rowb//256})) "
          f"seek=$(((({Y0}+y)*{W*4}+{X0*4})/256)) count={rowb//256} conv=notrunc 2>/dev/null; y=$((y+1)); done; echo drawn")
if shots:
    print(subprocess.run(ssh + [script], capture_output=True, text=True).stdout.strip(), len(shots), "shots at", X0, Y0)

# marks layer (separate band below the targets, same /dev/fb0 route)
n = a.marks
if n is None:
    st = subprocess.run(ssh + ["cat /sys/devices/j81-gpu/status"], capture_output=True, text=True).stdout
    m = re.search(r"crumb_last=(\d+)", st)
    n = int(m.group(1)) if m else 0
n = max(0, min(MAXM, n))
MY = Y0 + H + 24
mimg = bytearray(img_w * (SQ + 8) * 4)          # black band, 8 slots; filled slots white, empty slots a dim outline
for k in range(MAXM):
    for yy in range(SQ):
        for xx in range(SQ):
            x = SQGAP + k * (SQ + SQGAP) + xx
            edge = xx in (0, SQ - 1) or yy in (0, SQ - 1)
            c = 255 if k < n else (0x50 if edge else 0)
            o = ((4 + yy) * img_w + x) * 4
            mimg[o:o + 3] = bytes((c, c, c))
Path("/tmp/gpu-marks.raw").write_bytes(mimg)
subprocess.run(ssh + ["cat > /tmp/gpu-marks.raw"], stdin=open("/tmp/gpu-marks.raw", "rb"), check=True, stderr=subprocess.DEVNULL)
mh = SQ + 8
mscript = (f"y=0; while [ $y -lt {mh} ]; do dd if=/tmp/gpu-marks.raw of=/dev/fb0 bs=256 skip=$((y*{rowb//256})) "
           f"seek=$((({MY}+y)*{W*4}+{X0*4})/256)) count={rowb//256} conv=notrunc 2>/dev/null; y=$((y+1)); done; echo marks")
print(subprocess.run(ssh + [mscript], capture_output=True, text=True).stdout.strip(), n, "of", MAXM, "marks at", X0, MY)
