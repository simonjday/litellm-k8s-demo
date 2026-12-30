#!/usr/bin/env bash
# Run the harness in-cluster and save the results. Usage: bench.sh [quick]
. "$(dirname "$0")/lib.sh"
need jq
MODE="${1:-full}"
OUT="$REPO_ROOT/results/$(date +%Y%m%d-%H%M%S)-$MODE"
mkdir -p "$OUT"

k delete job gateway-bench --ignore-not-found
k apply -k "$REPO_ROOT/bench/overlays/$MODE"

echo "==> sampling CPU and memory while the job runs"
(
  while :; do
    k top pod --no-headers 2>/dev/null | awk -v t="$(date +%s)" '{print t","$1","$2","$3}' >> "$OUT/top.csv" || true
    # "top" can count reclaimable file cache. Anonymous memory is what the process holds.
    for w in statefulset/bifrost deployment/litellm statefulset/postgres; do
      k exec "$w" -- cat /sys/fs/cgroup/memory.stat 2>/dev/null \
        | awk -v t="$(date +%s)" -v w="${w#*/}" '$1=="anon"{a=$2} $1=="file"{f=$2} END{if(a) print t","w","a","f}' >> "$OUT/memory.csv" || true
    done
    sleep 10
  done
) &
SAMPLER=$!
trap 'kill $SAMPLER 2>/dev/null || true' EXIT

until [ -n "$(k get pod -l job-name=gateway-bench -o name)" ]; do sleep 1; done
k logs -f job/gateway-bench --pod-running-timeout=3m | tee "$OUT/run.log"
sed -n 's/^RESULT //p' "$OUT/run.log" > "$OUT/result.json"
[ -s "$OUT/result.json" ] || { echo "no result: see $OUT/run.log"; exit 1; }

{
  jq -r -f "$REPO_ROOT/jq/scenarios.jq" "$OUT/result.json"
  echo
  jq -r -f "$REPO_ROOT/jq/latency.jq" "$OUT/result.json"
  echo
  jq -rRn -f "$REPO_ROOT/jq/resources.jq" "$OUT/top.csv"
  echo
  jq -rRn -f "$REPO_ROOT/jq/memory.jq" "$OUT/memory.csv"
} > "$OUT/summary.md"
{
  echo "litellm $LITELLM_VERSION"; echo "bifrost $BIFROST_VERSION"
  colima version | head -1; k version 2>/dev/null; k get nodes -o wide
} > "$OUT/environment.txt"
echo; cat "$OUT/summary.md"; echo; echo "Saved to $OUT"
