#!/usr/bin/env python3
"""Claude Code usage for Waybar.

  claude_usage.py statusline   used by Claude Code: saves the plan limits it passes in
  claude_usage.py waybar       JSON for the Waybar module
  claude_usage.py details      full report in a terminal, refreshing until q is pressed

Limit percentages and reset times come from Claude Code's status line input.
Token counts are added up from the session logs in ~/.claude/projects.
Nothing is sent anywhere and no credentials are read.
"""
import json, os, select, sys, termios, time, tty
from datetime import datetime
from pathlib import Path

CACHE = Path.home() / ".cache" / "claude-usage.json"
LOGS = Path.home() / ".claude" / "projects"
KINDS = (("input_tokens", "Input"), ("output_tokens", "Output"),
         ("cache_creation_input_tokens", "Cache write"), ("cache_read_input_tokens", "Cache read"))
WINDOWS = (("five_hour", "Session (5 hours)", 5 * 3600), ("seven_day", "Week (7 days)", 7 * 86400))


def load_cache():
    try:
        return json.loads(CACHE.read_text())
    except (OSError, ValueError):
        return {}


def statusline():
    data = json.load(sys.stdin)
    cache = load_cache()
    limits = data.get("rate_limits")
    if limits:  # absent until a session's first reply; keep the last known values
        cache.update(limits=limits, seen=time.time())
        CACHE.parent.mkdir(exist_ok=True)
        tmp = CACHE.with_suffix(f".{os.getpid()}")
        tmp.write_text(json.dumps(cache))
        tmp.replace(CACHE)
    parts = [(data.get("model") or {}).get("display_name", "Claude")]
    context = (data.get("context_window") or {}).get("used_percentage")
    if context is not None:
        parts.append(f"context {context:.0f}%")
    for key, label in (("five_hour", "5h"), ("seven_day", "7d")):
        used = ((limits or {}).get(key) or {}).get("used_percentage")
        if used is not None:
            parts.append(f"{label} {used:.0f}%")
    print(" · ".join(parts))


def messages(since):
    """One usage record per API reply (the logs repeat a reply on several lines)."""
    seen = {}
    for path in LOGS.rglob("*.jsonl"):
        try:
            if path.stat().st_mtime < since:
                continue
            with open(path, errors="replace") as log:
                for line in log:
                    if '"usage"' not in line:
                        continue
                    try:
                        entry = json.loads(line)
                        message = entry["message"]
                        usage = message["usage"]
                        at = datetime.fromisoformat(entry["timestamp"].replace("Z", "+00:00")).timestamp()
                    except (ValueError, KeyError, TypeError):
                        continue
                    if at >= since and message.get("model") != "<synthetic>":
                        seen[(message.get("id"), entry.get("requestId"))] = (at, message.get("model", "?"), usage)
        except OSError:
            continue
    return list(seen.values())


def count(n):
    for size, unit in ((1e9, "B"), (1e6, "M"), (1e3, "k")):
        if n >= size:
            return f"{n / size:.1f}{unit}"
    return str(int(n))


def duration(seconds):
    minutes = int(max(seconds, 0) // 60)
    days, minutes = divmod(minutes, 1440)
    hours, minutes = divmod(minutes, 60)
    if days:
        return f"{days}d {hours}h"
    return f"{hours}h {minutes}m" if hours else f"{minutes}m"


def limit(cache, key):
    """Return (percent used, reset time). A window that has reset counts as 0%."""
    window = (cache.get("limits") or {}).get(key)
    if not window or window.get("used_percentage") is None:
        return None
    reset = window.get("resets_at")
    if reset and reset <= time.time():
        return 0.0, None
    return float(window["used_percentage"]), reset


def bar(percent, width=30):
    filled = min(round(percent / 100 * width), width)
    return "█" * filled + "░" * (width - filled)


def token_table(rows):
    totals = {key: sum(u.get(key) or 0 for _, _, u in rows) for key, _ in KINDS}
    lines = [f"  {label:<12}{count(totals[key]):>9}" for key, label in KINDS]
    lines.append(f"  {'Total':<12}{count(sum(totals.values())):>9}   in {len(rows)} replies")
    models = {}
    for _, model, usage in rows:
        models[model] = models.get(model, 0) + sum(usage.get(key) or 0 for key, _ in KINDS)
    for model, total in sorted(models.items(), key=lambda item: -item[1]):
        lines.append(f"    {model:<28}{count(total):>9}")
    return lines


def report():
    now, cache = time.time(), load_cache()
    midnight = datetime.now().replace(hour=0, minute=0, second=0, microsecond=0).timestamp()
    rows = messages(min(now - 7 * 86400, midnight))
    lines, starts = ["PLAN LIMITS"], {}
    for key, title, length in WINDOWS:
        state = limit(cache, key)
        starts[key] = now - length
        if not state:
            lines.append(f"  {title}: no data yet (send a message in Claude Code)")
            continue
        used, reset = state
        lines.append(f"  {title}")
        lines.append(f"    {bar(used)} {used:.0f}% used, {max(100 - used, 0):.0f}% left")
        if reset:
            starts[key] = reset - length
            when = datetime.fromtimestamp(reset).strftime("%a %d %b, %H:%M")
            lines.append(f"    resets in {duration(reset - now)}  ({when})")
        else:
            starts[key] = now  # reset since the last reading
            lines.append("    has reset; a new window starts with your next message")
    if cache.get("seen"):
        lines.append(f"  last reading {duration(now - cache['seen'])} ago")
    for title, start in (("THIS SESSION WINDOW", starts["five_hour"]), ("TODAY", midnight),
                         ("LAST 7 DAYS", now - 7 * 86400)):
        lines += ["", f"TOKENS: {title}"] + token_table([r for r in rows if r[0] >= start])
    lines += ["", "Tokens cover Claude Code on this laptop only. Limits are shared with",
              "claude.ai and other devices. Anthropic gives them as percentages."]
    return "\n".join(lines)


def waybar():
    cache = load_cache()
    session, week = limit(cache, "five_hour"), limit(cache, "seven_day")
    icon = "<span size='13000'>\U000f06a9</span>"
    text = f"{icon}   {session[0]:.0f}%" if session else f"{icon}   --"
    tip = []
    for name, state in (("Session", session), ("Week", week)):
        if state:
            back = f", resets in {duration(state[1] - time.time())}" if state[1] else ""
            tip.append(f"{name}: {state[0]:.0f}% used{back}")
    tip.append("Click for details" if tip else "Waiting for the first reading from Claude Code")
    worst = max((s[0] for s in (session, week) if s), default=0)
    level = "critical" if worst >= 90 else "warning" if worst >= 70 else "normal"
    print(json.dumps({"text": text, "tooltip": "\n".join(tip), "class": level}))


def details():
    old = termios.tcgetattr(sys.stdin)
    try:
        tty.setcbreak(sys.stdin)
        while True:
            body = report()
            print(f"\033[?25l\033[H\033[2J{body}\n\nq to close", end="", flush=True)
            if select.select([sys.stdin], [], [], 30)[0] and sys.stdin.read(1) in ("q", "\x1b"):
                break
    except KeyboardInterrupt:
        pass
    finally:
        termios.tcsetattr(sys.stdin, termios.TCSADRAIN, old)
        print("\033[?25h", end="")


if __name__ == "__main__":
    mode = sys.argv[1] if len(sys.argv) > 1 else ""
    {"statusline": statusline, "waybar": waybar, "details": details}.get(mode, lambda: print(report()))()
