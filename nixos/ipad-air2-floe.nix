# The iPad Air 2 RAM system with the Floe session (niri + Quickshell, https://github.com/mattonik/flow) on top (2026-12-04).
# A measurement and bring-up target: it is ipad-air2-ram.nix plus services.flow.enable. The kernel is still the payload's (Orchard's, boot/orchard-stage/j81-nixos).
# Open (docs/plans, notes): the closure size against the RAM budget (internal storage is allowed as the root since 2026-12-04), software rendering (the A8X has no GL
# driver yet: Floe's own README treats llvmpipe as a failed graphics validation), Floe's NetworkManager against this image's wpa_supplicant, touch/portrait.
{ lib, pkgs, ... }:
{
  imports = [ ./ipad-air2-ram.nix ];

  services.flow.enable = true;

  # Floe's session runs as a normal user: key-only ssh like root, in the groups a Wayland session on this hardware needs.
  users.users.floe = {
    isNormalUser = true;
    extraGroups = [ "wheel" "video" "input" "render" "networkmanager" ];
    openssh.authorizedKeys.keyFiles = [ ../boot/ssh/authorized_keys ];
  };
  security.sudo.wheelNeedsPassword = false;

  system.stateVersion = "25.11";
}
