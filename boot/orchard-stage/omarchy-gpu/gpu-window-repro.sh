#!/bin/sh
# Reproduce the first-window GPU hang (2026-12-06): the compositor on the GPU, one window opened, everything logged.
# Run in `orchard shell` as the tablet user (the desktop must be up; it is replaced for ~70 s, then the session loop restarts it).
#   sh gpu-window-repro.sh            compositor on GPU, then `foot` opened at 15 s
#   DUMP=1 sh gpu-window-repro.sh     the same with ZINK_DEBUG=nir NIR_DEBUG=print_fs: every shader the compositor sends (big log)
#   EXTRA_ENV="WLR_SCENE_DEBUG_DAMAGE=rerender" ...   extra compositor environment (space separated K=V); rerender = full redraw every frame
#   CLIENT="foot -e sleep 60" ...     another client (default: foot)
# Output (all in /tmp): gpu-window-labwc.log (labwc -d, plus NIR dump if DUMP=1), gpu-window-kernel.log (kernel lines,
# journalctl -k, before/after), gpu-window-shot-{a,b,c}.png (grim at 10/25/40 s). Safe parts as in gpu-hybrid.sh: lock file,
# newest live labwc, session loop STOPped and CONTinued only after the GPU compositor has ended.
# A GPU hang resets the GPU; the compositor may then stall (the 2026-12-06 symptom): `timeout` ends it at 70 s anyway.
LOCK=/tmp/gpu-window.lock
if [ -e "$LOCK" ] && kill -0 "$(cat $LOCK 2>/dev/null)" 2>/dev/null; then echo "another run is active ($(cat $LOCK)): refusing"; exit 1; fi
echo $$ > $LOCK; trap 'rm -f $LOCK' EXIT
LW=""; for p in $(pgrep -n -x labwc; pgrep -x labwc | sort -rn); do s=$(awk '{print $3}' /proc/$p/stat 2>/dev/null); [ -n "$s" ] && [ "$s" != Z ] && [ -r /proc/$p/environ ] && { LW=$p; break; }; done
[ -n "$LW" ] || { echo "no live labwc found: refusing"; exit 1; }
LOOP=$(ps -o ppid= -p $LW | tr -d ' ')
echo "$(date +%T) labwc $LW loop $LOOP"
journalctl -k --no-pager 2>/dev/null | tail -n 5 > /tmp/gpu-window-kernel.log
SINCE=$(date "+%Y-%m-%d %H:%M:%S")
echo "---- run starts $SINCE" >> /tmp/gpu-window-kernel.log
kill -STOP $LOOP
DUMP=${DUMP:-} CLIENT=${CLIENT:-foot} EXTRA_ENV=${EXTRA_ENV:-} python3 - "$LW" <<'PY'
import os, sys, time, subprocess, glob
env = {}
for kv in open(f"/proc/{sys.argv[1]}/environ", "rb").read().split(b"\0"):
    if b"=" in kv:
        k, v = kv.split(b"=", 1); env[k.decode()] = v.decode()
for k in ("LIBGL_ALWAYS_SOFTWARE", "PVR_A8_TEXFETCH_LEVEL", "VK_DRIVER_FILES"): env.pop(k, None)
# the installed Mesa (/usr/lib, new default read form), exactly what the session uses
env.update({"WLR_RENDERER": "gles2", "WLR_RENDER_DRM_DEVICE": "/dev/dri/renderD128", "WLR_DRM_DEVICES": "/dev/dri/card1",
            "MESA_LOADER_DRIVER_OVERRIDE": "zink", "PVR_I_WANT_A_BROKEN_VULKAN_DRIVER": "1", "MESA_SHADER_CACHE_DISABLE": "true"})
if os.environ.get("DUMP"): env.update({"ZINK_DEBUG": "nir", "NIR_DEBUG": "print_fs"})
for kv in os.environ.get("EXTRA_ENV", "").split():
    k, _, v = kv.partition("="); env[k] = v
os.kill(int(sys.argv[1]), 15)
for _ in range(50):
    if not os.path.exists(f"/proc/{sys.argv[1]}") or open(f"/proc/{sys.argv[1]}/stat").read().split()[2] == "Z": break
    time.sleep(0.2)
time.sleep(1.0)
log = os.open("/tmp/gpu-window-labwc.log", os.O_WRONLY | os.O_CREAT | os.O_TRUNC)
pid = os.fork()
if pid == 0:
    os.dup2(log, 1); os.dup2(log, 2)
    os.execve("/usr/bin/timeout", ["timeout", "-k", "5", "70", "/usr/bin/labwc", "-d", "-m"], env)
helper = os.fork()
if helper == 0:
    rt = env.get("XDG_RUNTIME_DIR", "/run/user/1000")
    def sockenv():
        s = sorted(glob.glob(rt + "/wayland-[0-9]"), key=os.path.getmtime)
        e = dict(env); e["WAYLAND_DISPLAY"] = os.path.basename(s[-1]) if s else "wayland-0"; return e
    t0 = time.time()
    def at(t): time.sleep(max(0, t0 + t - time.time()))
    at(10); subprocess.run(["grim", "/tmp/gpu-window-shot-a.png"], env=sockenv(), capture_output=True)
    at(15); subprocess.Popen(os.environ.get("CLIENT", "foot").split(), env=sockenv(), stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    at(25); subprocess.run(["grim", "/tmp/gpu-window-shot-b.png"], env=sockenv(), capture_output=True)
    at(40); subprocess.run(["grim", "/tmp/gpu-window-shot-c.png"], env=sockenv(), capture_output=True)
    os._exit(0)
os.waitpid(pid, 0)
time.sleep(2)
PY
journalctl -k --since "$SINCE" --no-pager 2>/dev/null | grep -iE 'powervr|pvr|adbe|fault|hang|timeout|resetting' | tail -n 40 >> /tmp/gpu-window-kernel.log
echo "$(date +%T) GPU labwc ended; resuming the session loop"
kill -CONT $LOOP
echo "results: /tmp/gpu-window-kernel.log /tmp/gpu-window-labwc.log /tmp/gpu-window-shot-*.png"
sed -n '/---- run starts/,$p' /tmp/gpu-window-kernel.log | grep -cE 'timed out|resetting the GPU' | sed 's/^/GPU hang lines: /'
