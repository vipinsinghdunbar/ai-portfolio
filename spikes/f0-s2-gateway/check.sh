#!/usr/bin/env bash
# F0-S2 acceptance checks against the running spike stack. Writes results.json to $1.
set -uo pipefail
OUT=${1:-results}
mkdir -p "$OUT"
GW=http://localhost:4000
LF=http://localhost:3000
MASTER=sk-spike-master
# Throwaway Langfuse project keys set in compose.yml (LANGFUSE_INIT_PROJECT_*), CI only.
LF_PK=pk-lf-spike
LF_SK=sk-lf-spike
BODY='{"model":"mock-reasoning","messages":[{"role":"user","content":"ping"}]}'
log () { echo "[$(date -u +%H:%M:%S)] $*"; }

wait_for () { # url name seconds
  for _ in $(seq 1 "$3"); do curl -fs "$1" >/dev/null 2>&1 && { log "$2 ready"; return 0; }; sleep 1; done
  log "$2 NOT ready"; return 1
}
wait_for "$GW/health/liveliness" litellm 300 || exit 1
wait_for "$LF/api/public/health" langfuse 300 || exit 1

# 1. Keyless call must be refused.
keyless=$(curl -s -o "$OUT/keyless.json" -w "%{http_code}" "$GW/chat/completions" \
  -H 'Content-Type: application/json' -d "$BODY")
log "keyless call -> HTTP $keyless"

# 2. A use-case virtual key with a tiny budget works once, then is blocked.
curl -s "$GW/key/generate" -H "Authorization: Bearer $MASTER" -H 'Content-Type: application/json' \
  -d '{"key_alias":"p1-mapping-spike","models":["mock-reasoning"],"max_budget":0.01,
       "metadata":{"use_case_id":"p1-mapping"}}' > "$OUT/key.json"
KEY=$(python3 -c 'import json,sys;print(json.load(open(sys.argv[1]))["key"])' "$OUT/key.json")
first=$(curl -s -o "$OUT/first.json" -w "%{http_code}" "$GW/chat/completions" \
  -H "Authorization: Bearer $KEY" -H 'Content-Type: application/json' -d "$BODY")
log "first call with budgeted key -> HTTP $first"

# 3. Disallowed model must be refused (separate key with ample budget, so budget is not the cause).
curl -s "$GW/key/generate" -H "Authorization: Bearer $MASTER" -H 'Content-Type: application/json' \
  -d '{"key_alias":"p2-judge-spike","models":["mock-reasoning"],"max_budget":100}' > "$OUT/key2.json"
KEY2=$(python3 -c 'import json,sys;print(json.load(open(sys.argv[1]))["key"])' "$OUT/key2.json")
other=$(curl -s -o "$OUT/other-model.json" -w "%{http_code}" "$GW/chat/completions" \
  -H "Authorization: Bearer $KEY2" -H 'Content-Type: application/json' \
  -d '{"model":"gpt-4o","messages":[{"role":"user","content":"ping"}]}')
log "call to a model outside the key's allow-list -> HTTP $other"

blocked=""; blocked_after=""
for i in $(seq 1 30); do
  code=$(curl -s -o "$OUT/budget.json" -w "%{http_code}" "$GW/chat/completions" \
    -H "Authorization: Bearer $KEY" -H 'Content-Type: application/json' -d "$BODY")
  if [ "$code" != "200" ] && grep -qi budget "$OUT/budget.json"; then
    blocked=$code; blocked_after=$i; break
  fi
  sleep 3
done
log "budget exhaustion -> HTTP ${blocked:-none} after ${blocked_after:-n/a} extra calls"
curl -s "$GW/key/info?key=$KEY" -H "Authorization: Bearer $MASTER" > "$OUT/key-info.json"

# 4. Trace visible in Langfuse.
traces=0
for _ in $(seq 1 40); do
  curl -s -u "$LF_PK:$LF_SK" "$LF/api/public/traces?limit=50" > "$OUT/traces.json"
  traces=$(python3 -c 'import json,sys;print(len(json.load(open(sys.argv[1])).get("data",[])))' \
    "$OUT/traces.json" 2>/dev/null || echo 0)
  [ "$traces" -gt 0 ] && break
  sleep 3
done
log "Langfuse traces -> $traces"

python3 - "$OUT" "$keyless" "$first" "$other" "${blocked:-}" "${blocked_after:-}" "$traces" <<'PY'
import json, sys
out, keyless, first, other, blocked, after, traces = sys.argv[1:8]
res = {
    "keyless_refused": keyless in ("401", "403"), "keyless_http": keyless,
    "budgeted_first_call_ok": first == "200", "first_http": first,
    "model_allowlist_enforced": other.startswith("4") and "budget" not in
        open(f"{out}/other-model.json").read().lower(), "other_model_http": other,
    "budget_blocked": bool(blocked), "budget_http": blocked or None,
    "budget_blocked_after_calls": int(after) if after else None,
    "langfuse_traces": int(traces), "trace_visible": int(traces) > 0,
}
res["all_passed"] = all(res[k] for k in ("keyless_refused", "budgeted_first_call_ok",
                                          "model_allowlist_enforced", "budget_blocked",
                                          "trace_visible"))
json.dump(res, open(f"{out}/results.json", "w"), indent=2)
print(json.dumps(res, indent=2))
sys.exit(0 if res["all_passed"] else 1)
PY
