#!/usr/bin/env bash
# Create the colima profile and deploy everything. Safe to re-run.
. "$(dirname "$0")/lib.sh"
need colima kubectl helm git openssl

CPUS="${CPUS:-6}" MEM="${MEM:-12}" DISK="${DISK:-40}"

echo "==> colima profile: $PROFILE"
if ! colima status "$PROFILE" >/dev/null 2>&1; then
  # --activate=false leaves your current docker/kubectl context alone
  colima start "$PROFILE" --kubernetes --cpu "$CPUS" --memory "$MEM" --disk "$DISK" --activate=false
fi
kubectl config set-context "$CTX" --namespace="$NS" >/dev/null
k wait --for=condition=Ready node --all --timeout=180s

echo "==> namespace and secrets"
k apply -f "$REPO_ROOT/platform/support/namespace.yaml"
"$REPO_ROOT/scripts/secrets.sh"

echo "==> support services"
k apply -k "$REPO_ROOT/platform/support"
k rollout status statefulset/postgres --timeout=180s
k rollout status deployment/mock-llm --timeout=180s
k rollout status deployment/kubernetes-mcp-server --timeout=180s

echo "==> charts"
"$REPO_ROOT/scripts/fetch-charts.sh"

echo "==> bifrost"
h upgrade --install bifrost "$REPO_ROOT/.charts/bifrost/helm-charts/bifrost" \
  -f "$REPO_ROOT/values/bifrost.yaml" --set image.tag="$BIFROST_VERSION" --wait --timeout 5m

echo "==> litellm"
h upgrade --install litellm "$REPO_ROOT/.charts/litellm/litellm/deploy/helm/litellm" \
  -f "$REPO_ROOT/values/litellm.yaml" --set image.tag="$LITELLM_VERSION" --wait --timeout 10m

echo "==> litellm virtual keys"
k delete job litellm-keys --ignore-not-found
k apply -k "$REPO_ROOT/platform/litellm-keys"
k wait --for=condition=complete job/litellm-keys --timeout=180s

k get pods
echo "Ready. Next: ./scripts/bench.sh"
