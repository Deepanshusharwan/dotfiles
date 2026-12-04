#!/usr/bin/env python3
"""Squiggly media progress bar for the swaync control centre.

swaync has no live progress widget, so while the panel is open this draws the bar
as an SVG, points a small stylesheet at it and asks swaync to reload its CSS once
a second. The bar is wavy while playing, straight while paused, hidden otherwise.

The bar is drawn behind an invisible swaync slider, which makes it draggable:
  wavebar.py get          print the position (0-1000) for the slider
  wavebar.py seek VALUE   jump to that position
"""
import fcntl, json, math, os, subprocess, sys, threading, time
from pathlib import Path

CACHE = Path.home() / ".cache" / "swaync-wavebar"
CSS = CACHE / "wavebar.css"
W, H = 400, 24
PLAYED, REST = "#cba6f7", "#45475a"
RUNTIME = Path(os.environ.get("XDG_RUNTIME_DIR", str(CACHE)))
PENDING = CACHE / "pending.json"        # where the slider is being dragged to
RELEASE = RUNTIME / "wavebar-release"   # touched by Hyprland when the left button is let go

visible = threading.Event()


def watch_panel():
    while True:
        p = subprocess.Popen(["swaync-client", "-s"], stdout=subprocess.PIPE, text=True)
        for line in p.stdout:
            try:
                visible.set() if json.loads(line)["visible"] else visible.clear()
            except (ValueError, KeyError):
                pass
        visible.clear()
        time.sleep(3)


def media():
    """Return (status, fraction played), or None if there is nothing to show."""
    r = subprocess.run(["playerctl", "metadata", "--format",
                        "{{status}}|{{position}}|{{mpris:length}}"],
                       capture_output=True, text=True, timeout=3)
    try:
        status, pos, length = r.stdout.strip().split("|")
        frac = min(max(float(pos) / float(length), 0.0), 1.0)
    except (ValueError, ZeroDivisionError):
        return None
    return (status, frac) if status in ("Playing", "Paused") else None


def svg(status, frac):
    x0, x1 = 6, W - 6
    x = x0 + (x1 - x0) * frac
    amp = 4.5 if status == "Playing" else 0
    steps = max(int(x - x0), 1)
    pts = []
    for i in range(steps + 1):
        px = x0 + (x - x0) * i / steps
        pts.append(f"{px:.1f},{H / 2 + amp * math.sin((px - x0) / 22 * 2 * math.pi):.2f}")
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" '
            f'viewBox="0 0 {W} {H}" fill="none" stroke-linecap="round" stroke-linejoin="round">'
            f'<path d="M{x:.1f},{H / 2} H{x1}" stroke="{REST}" stroke-width="4"/>'
            f'<polyline points="{" ".join(pts)}" stroke="{PLAYED}" stroke-width="3.5"/>'
            f'<rect x="{x - 3:.1f}" y="4" width="6" height="16" rx="3" fill="{PLAYED}"/></svg>')


def style(path):
    return (".control-center .widget-slider.wavebar scale trough {\n"
            "  min-height: 24px;\n"
            f'  background-image: url("{path.as_uri()}");\n'
            "  background-size: 100% 100%; background-repeat: no-repeat;\n}\n"
            ".control-center .widget-slider.wavebar { margin: 2px 14px 6px 14px; }\n"
            ".control-center .widget-slider.wavebar scale slider { min-height: 24px; }\n")


def position():
    """Return (seconds played, track length in seconds), or None."""
    r = subprocess.run(["playerctl", "metadata", "--format", "{{position}}|{{mpris:length}}"],
                       capture_output=True, text=True, timeout=3)
    try:
        pos, length = (float(v) / 1e6 for v in r.stdout.strip().split("|"))
    except ValueError:
        return None
    return (pos, length) if length > 0 else None


def read_pending():
    try:
        return json.loads(PENDING.read_text())
    except (OSError, ValueError):
        return None


def slider_command(args):
    started = time.time()
    with open(CACHE / "slider.log", "w") as log:
        print(time.strftime("%T"), *args, file=log)
    now = position()
    if args[0] == "get":
        print(round(now[0] / now[1] * 1000) if now else 0)
        return
    if not now:
        return
    value = float(args[1])
    with open(CACHE / "pending.lock", "w") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        old = read_pending()
        if old and started - old["at"] > 30:
            old = None
        if old and old["at"] > started:
            return  # a newer drag position is already stored
        # swaync may also call this when it merely syncs the slider
        if not old and abs(value / 1000 * now[1] - now[0]) <= 1.5:
            return
        tmp = PENDING.with_suffix(".tmp")
        tmp.write_text(json.dumps({"value": value, "at": started,
                                   "first": old["first"] if old else started}))
        tmp.replace(PENDING)


def handle_drag():
    """Seek once the mouse button is let go. Return True while still dragging."""
    drag = read_pending()
    if not drag:
        return False
    try:
        released = RELEASE.stat().st_mtime
    except OSError:
        released = 0
    idle = time.time() - drag["at"]
    # the margin covers a quick click, released before the slider command ran
    if released >= drag["first"] - 0.6 and idle > 0.15:
        PENDING.unlink(missing_ok=True)
        now = position()
        if now:
            target = drag["value"] / 1000 * now[1]
            subprocess.run(["playerctl", "position", f"{target:.2f}"], timeout=3)
            time.sleep(0.2)
        return False
    if idle > 30:
        PENDING.unlink(missing_ok=True)
        return False
    return True


def tile():
    """One period of the wave, repeated under the slider while dragging."""
    pts = " ".join(f"{x},{H / 2 + 4.5 * math.sin(x / 22 * 2 * math.pi):.2f}" for x in range(-2, 25))
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="22" height="{H}" viewBox="0 0 22 {H}">'
            f'<polyline points="{pts}" fill="none" stroke="{PLAYED}" stroke-width="3.5"/></svg>')


def reload_css():
    subprocess.run(["swaync-client", "-rs", "-sw"], capture_output=True, timeout=5)


def main():
    CACHE.mkdir(parents=True, exist_ok=True)
    if len(sys.argv) > 1:
        return slider_command(sys.argv[1:])
    lock = open(CACHE / "lock", "w")
    try:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        sys.exit(0)
    CSS.write_text("")
    (CACHE / "tile.svg").write_text(tile())
    PENDING.unlink(missing_ok=True)
    threading.Thread(target=watch_panel, daemon=True).start()
    last, n = None, 0
    while True:
        if not visible.wait(timeout=60):
            continue
        try:
            if handle_drag():
                time.sleep(0.05)  # no redraws while the mouse is down
                continue
            state = media()
            key = state and (state[0], round(state[1], 3))
            if key != last:
                if state:
                    n ^= 1  # alternate file names so GTK does not reuse a cached image
                    frame = CACHE / f"wave-{n}.svg"
                    frame.write_text(svg(*state))
                    CSS.write_text(style(frame))
                else:
                    CSS.write_text("")
                reload_css()
                last = key
        except subprocess.TimeoutExpired:
            pass
        for _ in range(8):  # wait 0.4 s, but notice a drag straight away
            if PENDING.exists():
                break
            time.sleep(0.05)


if __name__ == "__main__":
    main()
