#!/bin/bash
# Pulls the newest 'main' from GitHub when the Pi is online; does nothing (quickly) when offline.
# Safe: fast-forward only, so local station files (settings.json, calibration.json) and local edits are never overwritten.
# Run by the app service before the app starts, and from admin > System > Update.
REPO=https://github.com/Filip1441/lab_triangulacja.git
cd "$(dirname "$0")/.." || exit 0
LOG=$HOME/lab_diag/update.log
mkdir -p "$(dirname "$LOG")"
say() { echo "$(date '+%F %T') $*" | tee -a "$LOG"; }

if ! timeout 8 git ls-remote --exit-code "$REPO" main >/dev/null 2>&1; then
    say "offline or GitHub unreachable: no update"; exit 0
fi
if [ "$(git rev-parse --abbrev-ref HEAD)" != "main" ]; then
    git checkout -q main 2>/dev/null || { say "not on main and cannot switch: no update"; exit 0; }
fi
before=$(git rev-parse --short HEAD)
if timeout 40 git fetch -q "$REPO" main && git merge -q --ff-only FETCH_HEAD 2>/dev/null; then
    after=$(git rev-parse --short HEAD)
    if [ "$before" = "$after" ]; then say "already up to date ($after)"; else say "updated $before -> $after (restart the app to use it)"; fi
else
    say "update skipped: local history differs from main"
fi
exit 0
