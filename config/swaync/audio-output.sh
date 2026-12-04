#!/bin/bash
# Choose the sound output. Speakers and headphones sit in different sound card
# profiles, so this switches the profile when needed and then the default output.
# Usage: audio-output.sh speakers|headphones|monitor|menu
#        audio-output.sh is speakers|headphones|monitor    (prints true/false)

CARD=alsa_card.pci-0000_00_1f.3-platform-skl_hda_dsp_generic
SINK=alsa_output.pci-0000_00_1f.3-platform-skl_hda_dsp_generic.HiFi__
SPK_PROFILE="HiFi (HDMI1, HDMI2, HDMI3, Mic1, Mic2, Speaker)"
HP_PROFILE="HiFi (HDMI1, HDMI2, HDMI3, Headphones, Mic1, Mic2)"

sink_for() {
    case $1 in
        speakers)   echo "${SINK}Speaker__sink" ;;
        headphones) echo "${SINK}Headphones__sink" ;;
        monitor)    echo "${SINK}HDMI1__sink" ;;
        *) return 1 ;;
    esac
}

choose() {
    local sink
    sink=$(sink_for "$1") || { echo "unknown output: $1" >&2; exit 1; }
    # unplugged headphones cannot be made the output, so leave things as they are
    if [ "$1" = headphones ] && amixer -c sofhdadsp cget iface=CARD,name='Headphone Jack' | grep -q 'values=off'; then
        notify-send "Sound output" "Plug in your headphones first"
        exit 1
    fi
    case $1 in
        speakers)   pactl set-card-profile "$CARD" "$SPK_PROFILE" ;;
        headphones) pactl set-card-profile "$CARD" "$HP_PROFILE" ;;
    esac
    # the new output takes a moment to appear after a profile change
    for _ in $(seq 30); do
        if pactl list short sinks | cut -f2 | grep -qxF "$sink"; then
            pactl set-default-sink "$sink"
            return
        fi
        sleep 0.1
    done
    notify-send "Sound output" "$1 is not available"
    exit 1
}

case $1 in
    is) [ "$(pactl get-default-sink)" = "$(sink_for "$2")" ] && echo true || echo false ;;
    menu)
        pick=$(printf 'speakers\nheadphones\nmonitor\n' | wofi --dmenu --prompt "Sound output")
        [ -n "$pick" ] && choose "$pick" ;;
    *) choose "$1" ;;
esac
