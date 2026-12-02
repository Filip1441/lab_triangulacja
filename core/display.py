"""Monitor resolution for the kiosk: pick a mode the connected monitor can show, no hand editing of boot files.

Why: a mode forced in /boot/firmware/cmdline.txt (video=...@60) is sent even to a monitor that cannot show it
('Signal Error'). Here the mode comes from the monitor's own EDID list; when the monitor gives no EDID
(some DVI adapters), a safe 1280x720 mode is used. The admin can pick another one (admin > Display), and that
choice is remembered in ~/.config/lab_display.json.

Run at start-up: python3 -m core.display --auto   (the app service does this before the app starts).
"""
import json
import os
import re
import subprocess
import sys

CONF = os.path.expanduser("~/.config/lab_display.json")
MAX_CLOCK_MHZ = 150.0      # above this a single-link DVI adapter or old monitor fails
MAX_W, MAX_H = 1920, 1200
MIN_W = 1024               # the app needs at least this much room

# Standard timings added by hand when the monitor reports none (or lacks them): name -> xrandr modeline
PRESETS = {
    "1280x720":  "74.25 1280 1390 1430 1650 720 725 730 750 +hsync +vsync",
    "1280x1024": "108.00 1280 1328 1440 1688 1024 1025 1028 1066 +hsync +vsync",
    "1024x768":  "65.00 1024 1048 1184 1344 768 771 777 806 -hsync -vsync",
    "1920x1080": "148.50 1920 2008 2052 2200 1080 1084 1089 1125 +hsync +vsync",
}
SAFE_DEFAULT = "1280x720"


def _xr(args, timeout=15):
    try:
        p = subprocess.run(["xrandr"] + args, capture_output=True, text=True, timeout=timeout)
    except (OSError, subprocess.SubprocessError) as e:     # no xrandr / no X display (e.g. on a PC)
        return 1, str(e)
    return p.returncode, (p.stdout or "") + (p.stderr or "")


def parse(text):
    """xrandr --verbose text -> {name, connected, has_edid, modes:[{id,name,w,h,clock,hkhz,preferred,current}]} for the first
    connected output (None when no output is connected)."""
    out, cur, in_edid = None, None, False
    for line in text.splitlines():
        m = re.match(r"^(\S+) (connected|disconnected)", line)
        if m:
            if out is not None and out["connected"]:
                break
            out = {"name": m.group(1), "connected": m.group(2) == "connected", "has_edid": False, "modes": []}
            cur, in_edid = None, False
            continue
        if out is None or not out["connected"]:
            continue
        if re.match(r"^\s+EDID:\s*$", line):
            out["has_edid"], in_edid = True, True
            continue
        if in_edid and re.match(r"^\s+[0-9a-f]{32}\s*$", line):
            continue
        in_edid = False
        m = re.match(r"^\s+(\d+)x(\d+)\S*\s+\((0x[0-9a-f]+)\)\s+([\d.]+)MHz(.*)$", line)
        if m:
            flags = m.group(5)
            cur = {"id": m.group(3), "name": f"{m.group(1)}x{m.group(2)}", "w": int(m.group(1)), "h": int(m.group(2)),
                   "clock": float(m.group(4)), "hkhz": 0.0, "preferred": "+preferred" in flags,
                   "current": "*current" in flags}
            out["modes"].append(cur)
            continue
        m = re.match(r"^\s+h: width .* clock\s+([\d.]+)KHz", line)
        if m and cur is not None:
            cur["hkhz"] = float(m.group(1))
    return out if out is not None and out["connected"] else None


def usable(mode):
    return (mode["clock"] <= MAX_CLOCK_MHZ and MIN_W <= mode["w"] <= MAX_W and mode["h"] <= MAX_H)


def choose(output):
    """Mode to use automatically: ('mode', id) from the monitor's list, or ('preset', name) when it gives none."""
    if output["has_edid"]:
        cands = [m for m in output["modes"] if usable(m)]
        pref = [m for m in cands if m["preferred"]]
        if pref:
            return "mode", pref[0]["id"]
        if cands:
            best = max(cands, key=lambda m: (m["w"] * m["h"], -m["clock"]))
            return "mode", best["id"]
    return "preset", SAFE_DEFAULT


def load_choice():
    """'auto' or a name from PRESETS / a mode name saved by the admin."""
    try:
        with open(CONF) as f:
            return json.load(f).get("mode", "auto")
    except (OSError, ValueError):
        return "auto"


def save_choice(mode):
    os.makedirs(os.path.dirname(CONF), exist_ok=True)
    with open(CONF, "w") as f:
        json.dump({"mode": mode}, f)


def query():
    rc, text = _xr(["--verbose"])
    return parse(text) if rc == 0 else None


def apply_preset(output_name, name):
    """Adds (once) and activates a standard timing. Returns (ok, message)."""
    line = PRESETS[name]
    _xr(["--newmode", name] + line.split())            # fails harmlessly when it already exists
    _xr(["--addmode", output_name, name])
    rc, text = _xr(["--output", output_name, "--mode", name])
    return rc == 0, text.strip()


def apply_choice(choice):
    """Applies 'auto' or a named mode to the connected output. Returns a one-line description."""
    out = query()
    if out is None:
        return "no monitor connected"
    if choice in (None, "auto"):
        kind, val = choose(out)
    elif choice in PRESETS:
        kind, val = "preset", choice
    else:
        match = [m for m in out["modes"] if m["name"] == choice and m["clock"] <= 165.0]
        kind, val = ("mode", match[0]["id"]) if match else choose(out)
    if kind == "mode":
        rc, text = _xr(["--output", out["name"], "--mode", val])
        return f"{out['name']}: mode {val} ({'ok' if rc == 0 else text.strip()})"
    ok, text = apply_preset(out["name"], val)
    return f"{out['name']}: preset {val} ({'ok' if ok else text})"


def current_text():
    out = query()
    if out is None:
        return "no monitor connected"
    cur = [m for m in out["modes"] if m["current"]]
    c = cur[0] if cur else None
    now = f"{c['name']} @ {c['clock']:.1f} MHz, {c['hkhz']:.1f} kHz" if c else "unknown"
    return f"{out['name']}: {now}; monitor EDID: {'yes' if out['has_edid'] else 'NO (safe mode used)'}"


def available_names():
    out = query()
    names = []
    if out:
        names += [m["name"] for m in out["modes"] if m["clock"] <= 165.0]
    names += list(PRESETS)
    seen, res = set(), []
    for n in names:
        if n not in seen:
            seen.add(n)
            res.append(n)
    return res


if __name__ == "__main__":
    if "--auto" in sys.argv:
        print(apply_choice(load_choice()))
