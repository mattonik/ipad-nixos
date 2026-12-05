#!/bin/sh
# Hybrid GPU desktop test (compositor on the GPU, Qt shell on software), safe version.
# Refuses to start if another run is active, uses the NEWEST non-defunct labwc, and only resumes the session loop after the
# GPU compositor has really ended. Screenshots of the compositor's own output with grim at 20 s and 45 s.
LOCK=/tmp/gpu-hybrid.lock
if [ -e "$LOCK" ] && kill -0 "$(cat $LOCK 2>/dev/null)" 2>/dev/null; then echo "another hybrid run is active ($(cat $LOCK)): refusing"; exit 1; fi
echo $$ > $LOCK; trap 'rm -f $LOCK' EXIT
# a real labwc: not a zombie, newest first
LW=""; for p in $(pgrep -n -x labwc; pgrep -x labwc | sort -rn); do s=$(awk '{print $3}' /proc/$p/stat 2>/dev/null); [ -n "$s" ] && [ "$s" != Z ] && [ -r /proc/$p/environ ] && { LW=$p; break; }; done
[ -n "$LW" ] || { echo "no live labwc found: refusing"; exit 1; }
LOOP=$(ps -o ppid= -p $LW | tr -d ' ')
echo "$(date +%T) labwc $LW loop $LOOP"
kill -STOP $LOOP
python3 - "$LW" <<'PY'
import os, sys, time, subprocess
env = {}
for kv in open(f"/proc/{sys.argv[1]}/environ", "rb").read().split(b"\0"):
    if b"=" in kv:
        k, v = kv.split(b"=", 1); env[k.decode()] = v.decode()
env.pop("LIBGL_ALWAYS_SOFTWARE", None)
env.update({"WLR_RENDERER": "gles2", "WLR_RENDER_DRM_DEVICE": "/dev/dri/renderD128", "WLR_DRM_DEVICES": "/dev/dri/card1",
            "MESA_LOADER_DRIVER_OVERRIDE": "zink", "VK_DRIVER_FILES": "/tmp/a8vk-exp/lib/powervr_icd.json",
            "PVR_I_WANT_A_BROKEN_VULKAN_DRIVER": "1", "MESA_SHADER_CACHE_DISABLE": "true", "PVR_A8_TEXFETCH_LEVEL": "apple"})
os.kill(int(sys.argv[1]), 15)
# wait until the old compositor is really gone before starting ours
for _ in range(50):
    if not os.path.exists(f"/proc/{sys.argv[1]}") or open(f"/proc/{sys.argv[1]}/stat").read().split()[2] == "Z": break
    time.sleep(0.2)
time.sleep(1.0)
log = os.open("/tmp/gpu-hybrid-labwc.log", os.O_WRONLY | os.O_CREAT | os.O_TRUNC)
pid = os.fork()
if pid == 0:
    os.dup2(log, 1); os.dup2(log, 2)
    os.execve("/usr/bin/timeout", ["timeout", "-k", "5", "70", "/usr/bin/labwc", "-d", "-m"], env)
shots = os.fork()
if shots == 0:
    for t, name in ((20, "a"), (25, "b")):
        time.sleep(t)
        r = subprocess.run(["grim", f"/tmp/shot-{name}.png"], env=env, capture_output=True, text=True)
        open(f"/tmp/shot-{name}.log", "w").write(f"exit={r.returncode} {r.stderr}")
    os._exit(0)
os.waitpid(pid, 0)
time.sleep(2)   # the display must be free before the session loop starts its own compositor
PY
echo "$(date +%T) GPU labwc ended; resuming the session loop"
kill -CONT $LOOP
echo "$(date +%T) loop resumed"
