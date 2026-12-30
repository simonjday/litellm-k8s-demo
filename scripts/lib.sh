# Sourced by the other scripts. Works with macOS bash 3.2.
set -euo pipefail
REPO_ROOT="$(cd "$(dirname "$0")/.." && pwd)"
PROFILE="${PROFILE:-gateway-bench}"
CTX="colima-${PROFILE}"
NS="gateway-bench"
# shellcheck disable=SC1091
. "$REPO_ROOT/versions.env"

# Every call names the context, so a different current context is never touched.
# The namespace comes from the manifests and from the context itself.
k() { kubectl --context "$CTX" "$@"; }
h() { helm --kube-context "$CTX" "$@"; }

need() {
  for c in "$@"; do
    command -v "$c" >/dev/null || { echo "missing: $c (brew install $c)"; exit 1; }
  done
}
