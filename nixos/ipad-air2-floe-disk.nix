# The disk system with the Floe session (niri + Quickshell, https://github.com/mattonik/flow) on top.
{ config, lib, pkgs, ... }:
{
  imports = [ ./ipad-air2-orchard-disk.nix ];

  options.j81.softwareRender = lib.mkOption {
    type = lib.types.bool;
    default = true;
    description = "Render Qt Quick and OpenGL on the CPU until Qt on the A8X GPU is confirmed on hardware.";
  };

  config = {
    services.flow.enable = true;
    users.users.floe = {
      isNormalUser = true;
      extraGroups = [ "wheel" "video" "input" "render" "networkmanager" ];
      openssh.authorizedKeys.keyFiles = [ ../boot/ssh/authorized_keys ];
      # For Floe's lock screen at the tablet itself; ssh stays key-only.
      initialPassword = "floe";
    };
    security.sudo.wheelNeedsPassword = false;
    # No keyboard on a tablet: log straight into the session.
    services.greetd = {
      enable = true;
      settings.default_session = { command = "${config.programs.niri.package}/bin/niri-session"; user = "floe"; };
    };
    environment.sessionVariables = lib.mkIf config.j81.softwareRender {
      QT_QUICK_BACKEND = "software";
      LIBGL_ALWAYS_SOFTWARE = "1";
    };
  };
}
