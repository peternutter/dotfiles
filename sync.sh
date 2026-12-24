#!/usr/bin/env bash
# Pull these dotfiles and install them.
#   sync.sh         this machine
#   sync.sh --all   push this machine's commits, then pull + install on every machine
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")"

MACHINES="macbook claude-box runpod-cpu"
if [ "$(uname -s)" = Darwin ]; then SELF=macbook
elif [ -d /root/workspace/dotfiles ]; then SELF=claude-box
else SELF=runpod-cpu; fi

if [ -d "$(git rev-parse --git-path rebase-merge)" ] || [ -d "$(git rev-parse --git-path rebase-apply)" ] \
    || [ -f "$(git rev-parse --git-path MERGE_HEAD)" ] || [ -n "$(git ls-files --unmerged)" ]; then
    echo "ERROR: a merge or rebase is not finished in $PWD on $SELF. Finish it first." >&2
    exit 1
fi

# Local edits (/model writes into settings.json) are set aside for the pull and put back after it.
# If the same line changed upstream, upstream wins and the local edit stays in `git stash`.
if ! git -c core.hooksPath=/dev/null pull --rebase --autostash; then
    git rebase --abort 2>/dev/null || true
    echo "ERROR: could not pull on $SELF. Nothing was installed. Fix it by hand in $PWD." >&2
    exit 1
fi
if [ -n "$(git ls-files --unmerged)" ]; then
    clash="$(git diff --name-only --diff-filter=U)"
    git reset -q
    while IFS= read -r f; do git checkout -q HEAD -- "$f" 2>/dev/null || rm -f "$f"; done <<< "$clash"
    echo "WARNING: local edits on $SELF clash with the new version, so the new version is used for:" $clash >&2
    echo "Your edits are saved in: git stash list" >&2
fi
./install.sh --sync

[ "${1:-}" = --all ] || exit 0
git push
failed=""
for host in $MACHINES; do
    [ "$host" = "$SELF" ] && continue
    echo "=== $host"
    # shellcheck disable=SC2016
    ssh -o BatchMode=yes -o ConnectTimeout=10 "$host" \
        'd=~/.dotfiles; [ -d "$d" ] || d=/root/workspace/dotfiles; bash "$d/sync.sh"' || failed="$failed $host"
done
git status --short
if [ -n "$failed" ]; then
    echo "NOT SYNCED:$failed (offline, or see the error above). Run sync.sh there later." >&2
    exit 1
fi
