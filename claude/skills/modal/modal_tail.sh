#!/usr/bin/env bash
# modal_tail.sh -- follow the live logs of an app from any machine with Modal credentials.
#
# `modal app logs` does NOT follow by default (client >= 1.4): it prints the last 100
# entries and exits. This script passes --follow.
#
# Usage: modal_tail.sh <app-id|app-name> [more `modal app logs` flags]
#        modal_tail.sh                    (lists the apps)
set -euo pipefail
if [ $# -ge 1 ]; then exec modal app logs --follow "$@"; fi
modal app list
echo "follow one with: modal_tail.sh <app-id|app-name>"
