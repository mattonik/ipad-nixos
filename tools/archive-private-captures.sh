#!/bin/sh
# Archive artifacts/live/private (device captures, logarchives, old experiment results) to the NAS as a few large zstd tarballs, verify each,
# and only then delete the local copy. One family at a time (never more than one tarball in flight). Stage payloads and the files the
# build scripts read (stage-*, lib36, firmware-19h422, a9tools-*) stay local.
#   tools/archive-private-captures.sh            archive + verify + delete, family by family
#   KEEP_LOCAL=1 tools/archive-private-captures.sh   archive and verify, delete nothing
# Why tarballs: the NAS share is SMB over Tailscale and ~48,000 small files copied at about 1 MB/s; one stream is much faster.
set -eu
REPO=$(cd "$(dirname "$0")/.." && pwd)
SRC="$REPO/artifacts/live/private"
DEST=${DEST:-/Volumes/martin-1/Projects/Archive/ipad-nixos/private-captures-20261205}
[ -d "$SRC" ] || { echo "no $SRC"; exit 1; }
[ -d "$(dirname "$DEST")" ] || { echo "NAS not mounted: $(dirname "$DEST")"; exit 1; }
mkdir -p "$DEST"
cd "$SRC"
python3 - <<'PY' > /tmp/archive-families.txt
import os, fnmatch
keep = ["stage-*", "lib36", "firmware-19h422", "a9tools-*"]
fam = [("gpu-offline", ["gpu-offline"]), ("ios-logarchive", ["ios-logarchive-*"]), ("j81-ios", ["j81-ios-*"]), ("j81-entry", ["j81-entry-*"]),
       ("f3a-blob", ["f3a-blob*"]), ("j81-gpu-run", ["j81-gpu-run*"]), ("wifi", ["wifi-*"]), ("j81-linux", ["j81-linux-*"])]
names = sorted(os.listdir("."))
used = set(n for n in names if any(fnmatch.fnmatch(n, k) for k in keep))
out = []
for label, pats in fam:
    m = [n for n in names if n not in used and any(fnmatch.fnmatch(n, p) for p in pats)]
    used.update(m)
    if m: out.append((label, m))
rest = [n for n in names if n not in used]
if rest: out.append(("rest", rest))
for label, m in out:
    print(label + "\t" + "\t".join(m))
PY
while IFS='	' read -r label names; do
	set -- $(printf '%s' "$names" | tr '\t' ' ')
	n=$#; out="$DEST/$label.tar.zst"
	echo "== $label: $n top-level entries"
	if [ -f "$out" ] && [ "${REDO:-0}" != 1 ]; then echo "   exists, verifying instead of rewriting"; else
		COPYFILE_DISABLE=1 tar -cf - "$@" 2>/dev/null | zstd -3 -T0 -q | dd of="$out.part" bs=4m 2>/dev/null && mv "$out.part" "$out"
	fi
	zstd -t -q "$out" || { echo "   VERIFY FAILED (zstd -t): $label; local copy kept"; continue; }
	a=$(zstd -dc "$out" | tar -tf - | wc -l | tr -d ' '); b=$(find "$@" | wc -l | tr -d ' ')
	if [ "$a" = "$b" ]; then echo "   verified: $a entries, $(du -h "$out" | cut -f1) on the NAS"
		[ "${KEEP_LOCAL:-0}" = 1 ] || { rm -rf "$@"; echo "   local copy removed"; }
	else echo "   ENTRY COUNT MISMATCH ($a in the archive, $b local): $label; local copy kept"; fi
done < /tmp/archive-families.txt
echo ARCHIVE-DONE
