# The iPad Air 2 RAM system for Orchard's kernel (boot/orchard-stage/j81-nixos, 2026-12-04): ipad-air2-ram.nix plus a root shell on the USB serial port.
# Orchard's stage 1 brings the USB gadget up (ACM serial + ECM network) and the hand-off keeps it across switch_root; this gives the ACM port a getty so a
# failed ssh login is never a dead end. RAM-only development device, trusted host only: the serial shell logs in as root without a password.
{ lib, pkgs, ... }:
{
  imports = [ ./ipad-air2-ram.nix ];
  services.getty.autologinUser = "root";
  systemd.services."serial-getty@ttyGS0" = {
    enable = true;
    wantedBy = [ "getty.target" ];
    overrideStrategy = "asDropin";
  };
}
