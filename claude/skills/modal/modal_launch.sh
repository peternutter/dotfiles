#!/usr/bin/env bash
# modal_launch.sh -- run ONE long Modal job in a new window of the current tmux session.
#
# `modal run` is only a client. Without --detach the app stops when the client exits.
# This script adds --detach, streams the output in the window and copies it to a log file.
#
# Usage:   modal_launch.sh <window-name> <app.py[::function]> [args for the app...]
# Example: modal_launch.sh seed3 train.py::train --seed 3
#
# Point at the remote function (app.py::train). If you point at a local entrypoint, it must
# start work with .spawn(): when the client dies, .remote() and .map() calls are cancelled
# within two minutes, even with --detach.
#
# Env: MODAL_LOG_DIR  log folder (default: <git root or cwd>/logs/modal/<MODAL_SWEEP>)
#      MODAL_SWEEP    name that groups logs (default: adhoc)
set -euo pipefail

[ $# -ge 2 ] || { echo "usage: modal_launch.sh <window-name> <app.py[::function]> [args...]" >&2; exit 2; }
NAME="$1"; shift

command -v modal >/dev/null || { echo "ERROR: 'modal' is not on PATH" >&2; exit 1; }
[ -n "${TMUX:-}" ] || { echo "ERROR: not inside tmux. Use modal_batch.sh, which needs no tmux." >&2; exit 1; }
SESSION="$(tmux display-message -p '#S')"

ROOT="$(git rev-parse --show-toplevel 2>/dev/null || pwd)"
LOGDIR="${MODAL_LOG_DIR:-$ROOT/logs/modal/${MODAL_SWEEP:-adhoc}}"
mkdir -p "$LOGDIR"
LOG="$LOGDIR/$NAME.log"

RUN="modal run --detach $(printf '%q ' "$@")"
tmux new-window -t "$SESSION:" -n "$NAME" -c "$PWD" \
  "$RUN 2>&1 | tee $(printf '%q' "$LOG"); echo '[client exited; the app can still be running]'; read _"

echo "launched '$NAME' in tmux session '$SESSION'"
echo "  log:       $LOG"
echo "  re-attach: modal_tail.sh <app-id>   (the app id, ap-..., is in the first log lines)"
