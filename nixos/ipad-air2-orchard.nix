# The iPad Air 2 RAM system for Orchard's kernel (boot/orchard-stage/j81-nixos, 2026-12-04): ipad-air2-ram.nix plus a root shell on the USB serial port.
# Orchard's stage 1 brings the USB gadget up (ACM serial + ECM network) and the hand-off keeps it across switch_root; this gives the ACM port a getty so a
# failed ssh login is never a dead end. RAM-only development device, trusted host only: the serial shell logs in as root without a password.
{ lib, pkgs, ... }:
{
  imports = [ ./ipad-air2-ram.nix ];
  services.getty.autologinUser = "root";

  # Found on the first boot (2026-12-04): udev autoloads powervr without exp_hw_support, the first probe fails ("Unsupported GPU") and leaves the GPU powered,
  # so a later probe hits "the GPU is powered already". The option must be on the very first load.
  boot.extraModprobeConfig = "options powervr exp_hw_support=1";

  # The lock button is the Power key: NixOS shuts the system down on it by default (it did, on the first boot).
  services.logind.settings.Login.HandlePowerKey = "ignore";

  # Orchard's kernel drives the charger and gauge itself (charging_control = working in its device description), so the Hoolock-era scripts that poke the PMIC
  # over i2c are redundant here (charging-policy crash-looped on the first boot).
  systemd.services.charging-policy.enable = lib.mkForce false;
  systemd.services.power-logger.enable = lib.mkForce false;
  systemd.services."serial-getty@ttyGS0" = {
    enable = true;
    wantedBy = [ "getty.target" ];
    overrideStrategy = "asDropin";
  };
}
