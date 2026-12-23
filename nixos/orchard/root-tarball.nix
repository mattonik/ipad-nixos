# A NixOS root filesystem as one archive: the store closure of the system plus /nix/var/nix/profiles/system.
# /etc/floe-init holds the init= value the boot entry needs: the store path itself, because Orchard's initrd checks it before
# switching root, where the absolute profile link would not resolve.
system:
let
  inherit (system) pkgs;
  toplevel = system.config.system.build.toplevel;
  closure = pkgs.closureInfo { rootPaths = [ toplevel ]; };
in
pkgs.runCommand "${toplevel.name}-root" { nativeBuildInputs = [ pkgs.zstd ]; } ''
  mkdir -p skel/nix/var/nix/profiles skel/etc $out
  ln -s ${toplevel} skel/nix/var/nix/profiles/system
  touch skel/etc/NIXOS
  echo ${toplevel}/init > skel/etc/floe-init
  sed 's|^/||' ${closure}/store-paths > paths
  tar --numeric-owner --owner=0 --group=0 -cf - -C "$PWD/skel" . -C / -T "$PWD/paths" | zstd -T0 -3 > $out/root.tar.zst
''
