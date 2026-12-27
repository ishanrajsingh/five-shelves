#!/usr/bin/env bash
# Checks that a running demo shows real results and refuses changes.
set -euo pipefail
curl -fsS --retry 20 --retry-delay 3 --retry-all-errors --max-time 60 "$1/healthz" >/dev/null
curl -fsS --max-time 60 "$1/api/demo" | python3 -c '
import json, sys
r = json.load(sys.stdin)
ours, rule = (sum(r[k][3:]) / len(r[k][3:]) for k in ("ours", "rule"))
assert len(r["shops"]) == 10 and ours > rule, r
print(f"ok: finds {ours:.0f} in 100, the rule {rule:.0f}")
'
code=$(curl -s -o /dev/null -w '%{http_code}' -X POST -H 'Content-Type: application/json' -d '{"empty":true}' "$1/api/checks/1")
[ "$code" = 403 ] || { echo "a visitor could change data: $code"; exit 1; }
