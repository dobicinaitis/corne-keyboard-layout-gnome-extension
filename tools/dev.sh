#!/usr/bin/env bash
# Run a throwaway nested GNOME Shell with this extension enabled.
# Uses a temporary XDG_CONFIG_HOME so your real dconf settings are never touched.
set -euo pipefail

UUID="keyboard-layout@dobicinaitis.dev"
export XDG_CONFIG_HOME="$(mktemp -d)"
trap 'rm -rf "$XDG_CONFIG_HOME"' EXIT

dbus-run-session -- bash -c "
  dconf write /org/gnome/shell/disable-user-extensions false
  dconf write /org/gnome/shell/enabled-extensions \"['$UUID']\"
  # The host session may already have this extension on Super+K, so the nested
  # one uses a different shortcut (this settings database is throwaway).
  dconf write /org/gnome/shell/extensions/keyboard-layout/toggle-overlay \"['<Control><Alt>k']\"
  MUTTER_DEBUG_DUMMY_MODE_SPECS=1600x900 gnome-shell --devkit --wayland
"
