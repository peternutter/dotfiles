#!/usr/bin/env bash
# sync_secret.sh -- copy selected keys from a local .env file into a named Modal Secret.
#
# Functions do not see your local .env. They get keys from a Secret:
#     @app.function(secrets=[modal.Secret.from_name("my-secret")])
#
# Usage:   [ENV_FILE=path/to/.env] sync_secret.sh <secret-name> <KEY> [KEY...]
# Example: sync_secret.sh ml-keys HF_TOKEN WANDB_API_KEY
#
# This REPLACES the whole Secret, so name every key it must hold. A missing key is an
# error, not a warning. Values go through a private temp file, not the command line
# (`ps` shows command lines to every user on the machine).
set -euo pipefail

[ $# -ge 2 ] || { echo "usage: [ENV_FILE=.env] sync_secret.sh <secret-name> <KEY> [KEY...]" >&2; exit 2; }
NAME="$1"; shift
ENV_FILE="${ENV_FILE:-.env}"
[ -f "$ENV_FILE" ] || { echo "ERROR: $ENV_FILE not found" >&2; exit 1; }

TMP="$(mktemp)"                       # mktemp creates the file with mode 0600
trap 'rm -f "$TMP"' EXIT

python3 - "$ENV_FILE" "$TMP" "$@" <<'PY'
import json, sys
env_file, out, *keys = sys.argv[1:]
found = {}
for line in open(env_file, encoding="utf-8"):
    line = line.strip().removeprefix("export ").lstrip()
    if line.startswith("#") or "=" not in line:
        continue
    key, value = line.split("=", 1)
    value = value.strip()
    if len(value) >= 2 and value[0] == value[-1] and value[0] in "\"'":
        value = value[1:-1]
    found[key.strip()] = value
missing = [k for k in keys if not found.get(k)]
if missing:
    sys.exit(f"ERROR: missing or empty in {env_file}: {', '.join(missing)}. Secret not changed.")
json.dump({k: found[k] for k in keys}, open(out, "w", encoding="utf-8"))
PY

modal secret create "$NAME" --from-json "$TMP" --force
echo "secret '$NAME' now holds: $*"
