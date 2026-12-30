#!/usr/bin/env bash
# Check the harness and jq reports without a cluster. Needs python3 and jq.
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"; T="$(mktemp -d)"
trap 'kill $(jobs -p) 2>/dev/null; rm -rf "$T"' EXIT
PORT=18000 python3 "$ROOT/platform/support/mock_llm.py" & 
python3 "$ROOT/tests/fake_gateway.py" 14000 &
sleep 1
cp "$ROOT/bench/base/bench.py" "$T/"
jq '{direct: (.direct | .url = "http://127.0.0.1:18000"), litellm: (.litellm | .url = "http://127.0.0.1:14000")}' \
  "$ROOT/bench/base/targets.json" > "$T/targets.json"
LITELLM_KEY_FULL=full LITELLM_KEY_RESTRICTED=restricted LITELLM_KEY_LIMITED=limited \
  RATES=20 SECONDS_PER_STEP=2 ROUNDS=1 SETTLE_SECONDS=0 python3 -u "$T/bench.py" > "$T/run.log"
grep -v '^RESULT' "$T/run.log"
sed -n 's/^RESULT //p' "$T/run.log" > "$T/result.json"
jq -r -f "$ROOT/jq/scenarios.jq" "$T/result.json"
jq -r -f "$ROOT/jq/latency.jq" "$T/result.json"
jq -e '[.scenarios[].pass] | length == 10 and all' "$T/result.json" >/dev/null && echo "SELFTEST OK"
