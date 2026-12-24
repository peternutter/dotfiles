#!/usr/bin/env bash
# modal_batch.sh -- launch many detached Modal jobs, one log file per job, no tmux needed.
#
# Usage:   modal_batch.sh <sweep-name> <jobs-file>
#          ... | modal_batch.sh <sweep-name> -
# Job line: <job-name> <app.py[::function]> [args...]     ('#' starts a comment line)
# Example:  seed1 train.py::train --seed 1 --note "two words"
#
# App paths are relative to the current directory. Logs, pids and manifest.tsv go to
# <git root or cwd>/logs/modal/<sweep>/. Monitor with: modal_status.sh <sweep> --watch
set -euo pipefail

[ $# -eq 2 ] || { echo "usage: modal_batch.sh <sweep-name> <jobs-file|->" >&2; exit 2; }
SWEEP="$1"; SRC="$2"
[ "$SRC" = - ] && SRC=/dev/stdin
command -v modal >/dev/null || { echo "ERROR: 'modal' is not on PATH" >&2; exit 1; }

ROOT="$(git rev-parse --show-toplevel 2>/dev/null || pwd)"
DIR="$ROOT/logs/modal/$SWEEP"
mkdir -p "$DIR"

n=0
while read -r NAME ARGS || [ -n "$NAME" ]; do
  case "$NAME" in ''|\#*) continue;; esac
  [ -n "$ARGS" ] || { echo "ERROR: job '$NAME' has no app path" >&2; exit 2; }
  # Never overwrite the log of a job that may still be running.
  [ ! -e "$DIR/$NAME.log" ] || { echo "ERROR: $DIR/$NAME.log exists; use a new job or sweep name" >&2; exit 1; }
  # xargs splits the line and honours quotes, without evaluating it as shell code.
  argv=()
  while IFS= read -r a; do argv+=("$a"); done < <(printf '%s\n' "$ARGS" | xargs -n1 printf '%s\n')
  nohup modal run --detach "${argv[@]}" >"$DIR/$NAME.log" 2>&1 </dev/null &
  echo "$!" >"$DIR/$NAME.pid"
  printf '%s\t%s\n' "$NAME" "$ARGS" >>"$DIR/manifest.tsv"
  echo "launched $NAME -> $DIR/$NAME.log"
  n=$((n+1))
done <"$SRC"
[ "$n" -gt 0 ] || { echo "ERROR: no job lines in $2" >&2; exit 1; }
echo "$n job(s) launched. Monitor: modal_status.sh $SWEEP --watch"
