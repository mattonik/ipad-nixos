#!/bin/sh
# Run Qt/GTK apps on the GPU desktop one at a time and collect what Mesa refuses (2026-12-23, not yet run on hardware).
# Run in `orchard shell` as the tablet user, on an image WITHOUT the uwsm-app hybrid shim (e.g. entries gpu-qt-rebased / gpu-qt-control).
#   sh qt-gpu-apps.sh                 default app: omacalc
#   APPS="omacalc nautilus" sh qt-gpu-apps.sh      one gpu-window-repro.sh run (about 80 s) per app, in order
# Each app is started by gpu-window-repro.sh at 15 s with QT_QUICK_BACKEND unset, i.e. the GPU path the launcher gives it. The run
# ends the compositor after 70 s (see gpu-window-repro.sh). Per app, in /tmp: qt-<app>.app.log (app stdout/stderr, MESA_DEBUG
# warnings included), qt-<app>.labwc.log, qt-<app>.kernel.log, qt-<app>.shot-{a,b,c}.png, and one summary line in /tmp/qt-summary.txt:
# the count of "G5P refuses" lines (distinct texts listed), GPU timeouts, DEVICE_LOST, and whether the app logged a crash.
# A refusal text names the missing A8 form: that list is what the Qt fix needs.
D=$(dirname "$0")
[ -f "$D/gpu-window-repro.sh" ] || { echo "gpu-window-repro.sh not next to this script"; exit 1; }
if [ -e /usr/local/bin/uwsm-app ] && grep -q LIBGL_ALWAYS_SOFTWARE /usr/local/bin/uwsm-app 2>/dev/null; then
  echo "the hybrid uwsm-app shim is installed: apps would run on software GL, not the GPU. Refusing."; exit 1; fi
cat > /tmp/qt-client.sh <<'EOS'
#!/bin/sh
# started by gpu-window-repro.sh as CLIENT: the app with the compositor's zink variables, QT_QUICK_BACKEND unset, stderr kept
exec env -u QT_QUICK_BACKEND MESA_DEBUG=warn "$@" > "/tmp/qt-$(basename "$1").app.log" 2>&1
EOS
chmod +x /tmp/qt-client.sh
: > /tmp/qt-summary.txt
for app in ${APPS:-omacalc}; do
  # after a run the session loop restarts labwc: wait for a live one (up to 90 s) and let the session settle
  i=0; while [ $i -lt 45 ] && ! pgrep -x labwc >/dev/null; do sleep 2; i=$((i+1)); done; sleep 15
  echo "== $app $(date +%T)"
  rm -f /tmp/gpu-window-labwc.log
  CLIENT="/tmp/qt-client.sh $app" sh "$D/gpu-window-repro.sh"
  for s in a b c; do cp /tmp/gpu-window-shot-$s.png /tmp/qt-$app.shot-$s.png 2>/dev/null; done
  cp /tmp/gpu-window-kernel.log /tmp/qt-$app.kernel.log 2>/dev/null; cp /tmp/gpu-window-labwc.log /tmp/qt-$app.labwc.log 2>/dev/null
  AL=/tmp/qt-$app.app.log
  R=$(grep -h 'G5P refuses' "$AL" /tmp/qt-$app.labwc.log 2>/dev/null | sort | uniq -c | sort -rn)
  N=$(printf '%s\n' "$R" | grep -c 'G5P refuses')
  T=$(sed -n '/---- run starts/,$p' /tmp/qt-$app.kernel.log 2>/dev/null | grep -c 'timed out')
  L=$(grep -c 'DEVICE_LOST' "$AL" 2>/dev/null)
  C=$(grep -c -i -E 'segmentation|aborted|core dumped|fatal' "$AL" 2>/dev/null)
  echo "$app: distinct_refusals=$N gpu_timeouts=${T:-0} device_lost=${L:-0} crash_lines=${C:-0}" | tee -a /tmp/qt-summary.txt
  printf '%s\n' "$R" | sed 's/^/    /' | tee -a /tmp/qt-summary.txt
done
echo "summary: /tmp/qt-summary.txt"
