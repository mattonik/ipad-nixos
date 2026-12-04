#!/bin/sh
# Stage the j81-nixos Orchard example (2026-12-04): everything of the j81-gpu-stage example (runner, replays, modules list, private firmware) plus
# the NixOS hand-off init. Run j81-gpu-stage/build.sh first. Then build:
#   M=$(nix build .#m1n1 --no-link --print-out-paths)/m1n1.bin
#   cd ~/Work/Sandbox/orchardlinux/orchard-gpu && PATH=$HOME/.local/bin:$PATH bin/orchard build --device j81 --kernel ~/Work/Sandbox/orchardlinux/linux-main-gpu --loader $M examples/j81-nixos
set -eu
here=$(cd "$(dirname "$0")" && pwd)
O=$HOME/Work/Sandbox/orchardlinux/orchard-gpu/examples
rm -rf "$O/j81-nixos"; mkdir -p "$O/j81-nixos"
(cd "$O/j81-gpu-stage" && tar cf - --exclude=./out .) | (cd "$O/j81-nixos" && tar xf -)
sed -e 's/^name = .*/name = "j81-nixos"/' "$O/j81-gpu-stage/orchard.toml" > "$O/j81-nixos/orchard.toml"
cp "$here/init" "$O/j81-nixos/init"
cp "$here/nixos-handoff" "$O/j81-nixos/rootfs/usr/bin/nixos-handoff"
chmod 755 "$O/j81-nixos/init" "$O/j81-nixos/rootfs/usr/bin/nixos-handoff"
echo "http://172.16.42.2:8000/" > "$O/j81-nixos/rootfs/etc/j81-nixos-url" 2>/dev/null || { mkdir -p "$O/j81-nixos/rootfs/etc"; echo "http://172.16.42.2:8000/" > "$O/j81-nixos/rootfs/etc/j81-nixos-url"; }
mkdir -p "$O/j81-nixos/rootfs/root/.ssh"   # the public key only (sshd's second place to look; the hand-off copies /root/.ssh into the new root)
cp "$here/../../ssh/authorized_keys" "$O/j81-nixos/rootfs/root/.ssh/authorized_keys"
# Wi-Fi firmware under the names Orchard's kernel asks for (devices/j81/firmware.json outputs: board type apple,rieslinga); private, never committed
W="$here/../../../firmware/j81-12B410/wifi/C-4350__s-C2"
if [ -d "$W" ]; then
  B="$O/j81-nixos/rootfs/lib/firmware/brcm"; mkdir -p "$B"
  cp "$W/rieslinga.trx" "$B/brcmfmac4350c2-pcie.apple,rieslinga.bin"
  cp "$W/rieslinga.clmb" "$B/brcmfmac4350c2-pcie.apple,rieslinga.clm_blob"
  cp "$W/rieslinga.txcb" "$B/brcmfmac4350c2-pcie.apple,rieslinga.txcap_blob"
  cp "$W/P-rieslinga_M-CIDR_V-u__m-2.1.txt" "$B/brcmfmac4350c2-pcie.apple,rieslinga-CIDR-u-2.1.txt"
  cp "$W/P-rieslinga_M-CIDR_V-u__m-2.1.txt" "$B/brcmfmac4350c2-pcie.apple,rieslinga.txt"
fi
echo "staged $O/j81-nixos"
