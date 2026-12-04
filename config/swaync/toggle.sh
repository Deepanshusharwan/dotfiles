#!/bin/sh
# Quick toggles for the swaync control centre.
# Usage: toggle.sh wifi|bt|sink|mic get|set     ("set" reads $SWAYNC_TOGGLE_STATE)
on() { [ "$SWAYNC_TOGGLE_STATE" = true ]; }
say() { if "$@" >/dev/null 2>&1; then echo true; else echo false; fi; }

case "$1:$2" in
    wifi:get) say sh -c 'nmcli radio wifi | grep -qx enabled' ;;
    wifi:set) if on; then nmcli radio wifi on; else nmcli radio wifi off; fi ;;
    bt:get)   say sh -c 'bluetoothctl show | grep -q "Powered: yes"' ;;
    bt:set)   if on; then bluetoothctl power on; else bluetoothctl power off; fi ;;
    sink:get) say sh -c 'wpctl get-volume @DEFAULT_AUDIO_SINK@ | grep -q MUTED' ;;
    sink:set) if on; then s=1; else s=0; fi; wpctl set-mute @DEFAULT_AUDIO_SINK@ "$s" ;;
    mic:get)  say sh -c 'wpctl get-volume @DEFAULT_AUDIO_SOURCE@ | grep -q MUTED' ;;
    mic:set)  if on; then s=1; else s=0; fi; wpctl set-mute @DEFAULT_AUDIO_SOURCE@ "$s" ;;
    *) echo "usage: $0 wifi|bt|sink|mic get|set" >&2; exit 1 ;;
esac
