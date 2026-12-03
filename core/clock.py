"""Station clock: sync status, manual setting (admin) and lesson slot labels.

The Pi has no battery clock, so after a power-up without network the time is wrong until NTP syncs.
Lesson slots are only a label derived from the real time. Files are always named by their exact timestamp,
so changing the schedule never renames or loses anything already saved.
"""
import subprocess
import time
from datetime import datetime, timedelta

import config

DEFAULT_SLOTS = ["08:15", "11:15", "14:15"]
EARLY_MIN = 15          # a slot is shown from this many minutes before its start (students arrive early)


def _run(args, timeout=10):
    p = subprocess.run(args, capture_output=True, text=True, timeout=timeout)
    return p.returncode, ((p.stdout or "") + (p.stderr or "")).strip()


_sync_cache = [0.0, None]


def ntp_synced(max_age=30.0):
    """True/False from timedatectl (cached), None when it cannot be read (e.g. on a PC)."""
    now = time.time()
    if now - _sync_cache[0] < max_age:
        return _sync_cache[1]
    try:
        rc, out = _run(["timedatectl", "show", "-p", "NTPSynchronized", "--value"], 5)
        val = (out.strip() == "yes") if rc == 0 and out.strip() in ("yes", "no") else None
    except (OSError, subprocess.SubprocessError):
        val = None
    _sync_cache[0], _sync_cache[1] = now, val
    return val


def parse_slots(values):
    """['08:15', ...] -> sorted list of valid 'HH:MM' strings (bad entries dropped)."""
    out = []
    for v in values or []:
        try:
            h, m = str(v).strip().split(":")
            h, m = int(h), int(m)
            if 0 <= h < 24 and 0 <= m < 60:
                out.append(f"{h:02d}:{m:02d}")
        except ValueError:
            pass
    return sorted(set(out))


def slot_for(dt, slots, minutes):
    """(label, start_dt, end_dt) of the lesson slot that dt falls in, else None."""
    best = None
    for s in parse_slots(slots):
        h, m = map(int, s.split(":"))
        start = dt.replace(hour=h, minute=m, second=0, microsecond=0)
        end = start + timedelta(minutes=minutes)
        if start - timedelta(minutes=EARLY_MIN) <= dt < end:
            best = (s, start, end)
    return best


def slot_text(dt, slots, minutes):
    sl = slot_for(dt, slots, minutes)
    return f"lesson {sl[0]}" if sl else ""


def set_time(dt):
    """Sets the system clock (turns NTP off first, otherwise timedatectl refuses). Returns (ok, message)."""
    try:
        _run(["sudo", "-n", "timedatectl", "set-ntp", "false"])
        rc, out = _run(["sudo", "-n", "timedatectl", "set-time", dt.strftime("%Y-%m-%d %H:%M:%S")])
    except (OSError, subprocess.SubprocessError) as e:
        return False, str(e)
    _sync_cache[0] = 0.0
    if rc == 0:
        _trusted[0] = True
    return rc == 0, out or "ok"


def use_network_time():
    try:
        rc, out = _run(["sudo", "-n", "timedatectl", "set-ntp", "true"])
    except (OSError, subprocess.SubprocessError) as e:
        return False, str(e)
    _sync_cache[0] = 0.0
    return rc == 0, out or "ok"


# ---------- remembered time (the Pi has no battery clock and is usually offline) ----------
import os
LAST_FILE = os.path.expanduser("~/.config/lab_lasttime")


_trusted = [False]   # True once the time is known to be right in this run: NTP synced, set by hand, or restored


def save_last_time():
    """Writes the current time every few minutes, so a power cut loses little. A clock nobody has confirmed is never saved,
    otherwise a wrong time would be remembered and restored after the next boot."""
    if ntp_synced():
        _trusted[0] = True
    if not _trusted[0]:
        return
    try:
        os.makedirs(os.path.dirname(LAST_FILE), exist_ok=True)
        with open(LAST_FILE, "w") as f:
            f.write(str(int(time.time())))
    except OSError:
        pass


def restore_last_time():
    """If the clock is behind the last remembered time (booted offline), move it forward. Returns True when it did."""
    try:
        with open(LAST_FILE) as f:
            last = int(f.read().strip())
    except (OSError, ValueError):
        return False
    if ntp_synced() or time.time() >= last:
        return False
    ok, _ = set_time(datetime.fromtimestamp(last))
    _trusted[0] = _trusted[0] or ok
    return ok
