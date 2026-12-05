#!/bin/sh
# Repair a Linux-builder VM whose guest cannot boot because its own boot closure is hidden by whiteouts in the writable store layer
# (incident 2026-12-04: initrd stops at "Failed to start Find NixOS closure", sshd never comes up). The running guest looks fine until
# it is stopped. See docs/build-infrastructure.md ("Boot closure hidden by whiteouts").
#
#   tools/builder-repair-whiteouts.sh          VM must be stopped. Makes a compressed backup, replays the ext4 journal, removes every
#                                              whiteout in /upper that names a path of the guest's boot closure (store-paths of the
#                                              closure-info the launcher bakes into store-*.img), then runs e2fsck -fn.
#   SKIP_BACKUP=1                              skip the zstd backup (needs ~9 GB free on the Mac for the backup otherwise)
# Needs podman (any Debian image with network) and zstd. Only directory entries are removed, no data blocks of real store paths.
set -eu
REPO=$(cd "$(dirname "$0")/.." && pwd)
DISK="$REPO/nixos.qcow2"
BACKUP_DIR=${BACKUP_DIR:-$REPO/../builder-backup}
[ -f "$DISK" ] || { echo "no $DISK"; exit 1; }
if pgrep -f "bin/vzvm $REPO/vzvm.json" >/dev/null 2>&1; then echo "the builder VM is running: stop it first (tools/builder.sh stop; if it refuses, FORCE=1 tools/builder.sh stop)"; exit 1; fi
RUN=$(readlink -f "$REPO/result-linux-builder/bin/create-builder" | xargs cat | grep -o '/nix/store/[a-z0-9]*-run-builder/bin/run-builder' | head -1 | xargs cat | grep -o '/nix/store/[a-z0-9]*-nixos-vm/bin/run-nixos-vm' | head -1)
PATHS=$(grep -o '/nix/store/[a-z0-9]*-closure-info/store-paths' "$RUN" | head -1)
[ -f "$PATHS" ] || { echo "cannot find the closure-info store-paths of the launcher (looked in $RUN)"; exit 1; }
if [ "${SKIP_BACKUP:-0}" != 1 ]; then
	mkdir -p "$BACKUP_DIR"; out="$BACKUP_DIR/nixos.qcow2.pre-repair.$(date +%Y%m%dT%H%M%S).zst"
	echo "backup -> $out"; zstd -3 -T0 -q "$DISK" -o "$out" && zstd -t -q "$out" && echo "backup verified"
fi
W=$(mktemp -d "$REPO/.tmp-repair.XXXXXX"); trap 'rm -rf "$W"' EXIT
cp "$PATHS" "$W/store-paths"
cat > "$W/repair.sh" <<'IN'
set -e
apt-get update -qq >/dev/null 2>&1; apt-get install -y -qq e2fsprogs >/dev/null 2>&1
e2fsck -p /disk.img 2>&1 | tail -2 || true
debugfs -R "ls -l /upper" /disk.img 2>/dev/null | awk '$2=="20000" {print $NF}' | sort > /tmp/white.txt
sed 's#/nix/store/##' /r/store-paths | sort > /tmp/closure.txt
echo "whiteouts: $(wc -l < /tmp/white.txt); of the boot closure: $(comm -12 /tmp/white.txt /tmp/closure.txt | wc -l)"
comm -12 /tmp/white.txt /tmp/closure.txt | sed 's#^#rm /upper/#' > /tmp/cmds.txt
debugfs -w -f /tmp/cmds.txt /disk.img > /tmp/debugfs.out 2>&1 || true
echo "whiteouts left: $(debugfs -R 'ls -l /upper' /disk.img 2>/dev/null | awk '$2=="20000" {c++} END {print c+0}')"
e2fsck -fn /disk.img 2>&1 | tail -3
IN
podman run --rm --network=host -v "$DISK:/disk.img:rw" -v "$W:/r:ro" docker.io/library/debian:trixie bash /r/repair.sh
echo "done; start the VM with: tools/builder.sh start, then tools/builder.sh status (expect: guest boot closure: ok)"
