# iPad Air 2 (J81): NixOS as an installed system on Orchard's boot chain, served from a disk image on the Mac (`orchard launch --disk`).
# Orchard provides the kernel, its initrd, the DTB and the boot entry; tools/image-make-floe.sh copies that kernel's modules and the private
# firmware from a donor Orchard image into the root (/lib/modules, /lib/firmware). Neither ever enters the Nix store or Git.
# The iPad's internal storage is not mounted or written. Development device, trusted host only: the USB serial port logs in as root.
{ config, lib, pkgs, orchardMesa, ... }:
let
  # Port of omarchy-a's usr/lib/orchard/wifi-address (MIT): public Wi-Fi firmware carries a placeholder MAC address.
  wifiAddress = pkgs.writeShellScript "orchard-wifi-address" ''
    set -eu
    export PATH=${lib.makeBinPath [ pkgs.coreutils pkgs.iproute2 ]}
    for path in /sys/class/net/*; do
      [ "$(cat "$path/address")" = 02:00:00:00:00:00 ] || continue
      serial=$(tr -d '\000' < /proc/device-tree/serial-number)
      bytes=$(printf 'orchard-wifi-address:%s' "$serial" | sha256sum | cut -c1-12)
      first=$(printf '%02x' $(( (0x$(echo "$bytes" | cut -c1-2) & 0xfc) | 0x02 )))
      ip link set dev "''${path##*/}" address "$first$(echo "$bytes" | cut -c3-12 | sed 's/../:&/g')"
    done
  '';
in
{
  nixpkgs.hostPlatform = "aarch64-linux";
  networking.hostName = "ipad-air2";
  system.stateVersion = "25.11";

  # Orchard owns kernel, initrd and boot entry (orchard docs/boot-contract.md); the entry passes root=PARTUUID= and init=.
  boot.kernel.enable = false;
  boot.initrd.enable = false;
  boot.loader.grub.enable = false;
  boot.bootspec.enable = false;
  system.switch.enable = false;
  fileSystems."/" = { device = "/dev/disk/by-label/floe-root"; fsType = "ext4"; };
  boot.extraModprobeConfig = "options powervr exp_hw_support=1";

  hardware.graphics.enable = true;
  hardware.graphics.package = pkgs.callPackage ./orchard/mesa.nix { src = orchardMesa; };
  hardware.bluetooth.enable = true;

  # Orchard's initrd creates the USB gadget (network usb0, serial ttyGS0) before this system starts.
  networking.networkmanager.enable = true;
  networking.networkmanager.unmanaged = [ "interface-name:usb0" ];
  networking.firewall.enable = false;
  systemd.services.orchard-usb-network = {
    description = "USB network for the computer: 172.16.42.1 here, DHCP hands out .2";
    bindsTo = [ "sys-subsystem-net-devices-usb0.device" ];
    after = [ "sys-subsystem-net-devices-usb0.device" ];
    wantedBy = [ "multi-user.target" "sys-subsystem-net-devices-usb0.device" ];
    path = [ pkgs.iproute2 ];
    preStart = ''
      ip -4 address show dev usb0 | grep -q 'inet ' || ip address add 172.16.42.1/30 dev usb0
      ip link set usb0 up
    '';
    serviceConfig = {
      ExecStart = "${pkgs.busybox}/bin/udhcpd -f ${pkgs.writeText "udhcpd.conf" ''
        start 172.16.42.2
        end 172.16.42.2
        interface usb0
        lease_file /run/udhcpd.leases
        option subnet 255.255.255.252
      ''}";
      Restart = "on-failure";
    };
  };
  services.udev.extraRules = ''
    ACTION=="add", SUBSYSTEM=="net", ATTR{address}=="02:00:00:00:00:00", RUN+="${wifiAddress}"
  '';

  services.openssh = {
    enable = true;
    settings = { PasswordAuthentication = false; PermitRootLogin = "prohibit-password"; };
  };
  users.users.root.openssh.authorizedKeys.keyFiles = [ ../boot/ssh/authorized_keys ];
  systemd.services."serial-getty@ttyGS0" = {
    wantedBy = [ "getty.target" ];
    overrideStrategy = "asDropin";
    serviceConfig.ExecStart = [ "" "${pkgs.util-linux}/sbin/agetty --autologin root --keep-baud 115200 ttyGS0 vt220" ];
  };

  # The lock button is the Power key, and suspend is unproven on this hardware.
  services.logind.settings.Login.HandlePowerKey = "ignore";
  systemd.sleep.extraConfig = "AllowSuspend=no\nAllowHibernation=no";

  environment.systemPackages = with pkgs; [ iw iproute2 evtest vulkan-tools mesa-demos ];
  documentation.enable = false;
}
