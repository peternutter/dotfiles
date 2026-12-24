#!/usr/bin/env bash
# refresh.sh -- update the local docs snapshot, then show live prices next to pricing.json.
#
# Docs and section map are replaced automatically. pricing.json is edited by hand: compare
# the two price lists that this script prints, then change the file and its _meta.as_of.
# Usage: bash refresh.sh      (from any directory)
set -euo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REF="$HERE/references"
TMP="$(mktemp -d)"
trap 'rm -rf "$TMP"' EXIT

echo "== docs =="
curl -fsSL https://modal.com/llms-full.txt -o "$TMP/full"
curl -fsSL https://modal.com/llms.txt      -o "$TMP/index"
# The docs contain example credentials that look real. Redact them, or push protection
# on the git host blocks the commit.
sed -E -e 's/dckr_pat_[A-Za-z0-9_-]+/dckr_pat_REDACTED/g' \
       -e 's/(^|[^A-Za-z0-9_-])(ak|as|wk|ws)-[A-Za-z0-9]{16,}/\1\2-REDACTED/g' "$TMP/full" > "$REF/modal-docs-full.txt"
cp "$TMP/index" "$REF/modal-docs-index.txt"
# Headings only; '#' lines inside code fences are comments, not headings.
awk '/^ *```/ {code = !code; next} !code && /^##? / {print NR ":" $0}' \
  "$REF/modal-docs-full.txt" > "$REF/section-map.txt"
wc -l "$REF/modal-docs-full.txt" "$REF/section-map.txt"

echo "== prices in pricing.json =="
python3 - "$REF/pricing.json" <<'PY'
import json, sys
p = json.load(open(sys.argv[1]))
print("as_of", p["_meta"]["as_of"])
for name, rate in p["gpu_per_hour"].items():
    print(f"  {name}: {rate}")
PY
echo "== live prices =="
if ! command -v modal >/dev/null || ! modal billing rates; then
  echo "'modal billing rates' did not work (needs the client and a login)."
  echo "Compare by hand with https://modal.com/pricing"
fi
