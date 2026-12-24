#!/usr/bin/env bash
# modal_status.sh -- one line per job of a sweep: state, app id, last log text.
#
# States come from the local client log, so they are a hint, not the truth on Modal:
#   RUNNING   client process is alive
#   DETACHED  client is gone and the log has no end marker; the app can still be running
#   DONE / ERROR / DONE+ERR   a marker was found in the log
# For the truth use: modal app list, or modal_tail.sh <app-id>.
#
# Usage: modal_status.sh <sweep-name> [--watch]       (--watch refreshes every 30 s)
# Env:   DONE_RE / ERR_RE   override the markers (extended regex)
set -euo pipefail

ROOT="$(git rev-parse --show-toplevel 2>/dev/null || pwd)"
if [ $# -lt 1 ]; then
  echo "usage: modal_status.sh <sweep-name> [--watch]" >&2
  echo "sweeps in $ROOT/logs/modal:" >&2; ls "$ROOT/logs/modal" >&2 || true
  exit 2
fi
SWEEP="$1"
DIR="$ROOT/logs/modal/$SWEEP"
[ -d "$DIR" ] || { echo "ERROR: no such sweep folder: $DIR" >&2; exit 1; }
DONE_RE="${DONE_RE:-App completed}"
ERR_RE="${ERR_RE:-Traceback|CUDA out of memory|App aborted|Error:}"

show() {
  echo "== $SWEEP  $(date -u +%H:%M:%SZ) =="
  local log name st err don pid app
  for log in "$DIR"/*.log; do
    [ -e "$log" ] || { echo "(no logs in $DIR)"; return; }
    name="$(basename "$log" .log)"
    err=0; don=0
    grep -qE "$ERR_RE" "$log" && err=1
    grep -qE "$DONE_RE" "$log" && don=1
    pid="$(cat "$DIR/$name.pid" 2>/dev/null || true)"
    if   [ $don = 1 ] && [ $err = 1 ]; then st=DONE+ERR
    elif [ $don = 1 ]; then st=DONE
    elif [ $err = 1 ]; then st=ERROR
    elif [ -n "$pid" ] && kill -0 "$pid" 2>/dev/null; then st=RUNNING
    elif [ -z "$pid" ] && command -v fuser >/dev/null && fuser "$log" >/dev/null 2>&1; then st=RUNNING
    else st=DETACHED
    fi
    app="$(grep -oE '/ap-[A-Za-z0-9]+' "$log" | head -1 | tr -d / || true)"
    printf '%-9s %-20s %-26s %s\n' "$st" "$name" "${app:--}" "$(tail -c 400 "$log" | tr '\n\r' '  ' | tail -c 90)"
  done
}

if [ "${2:-}" = --watch ]; then
  while true; do clear; show; sleep 30; done
else
  show
fi
