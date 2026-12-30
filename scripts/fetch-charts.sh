#!/usr/bin/env bash
# Sparse-clone both charts at pinned tags, so the chart matches the image.
. "$(dirname "$0")/lib.sh"
fetch() { # name url ref path
  dest="$REPO_ROOT/.charts/$1"
  if [ -f "$dest/.ref" ] && [ "$(cat "$dest/.ref")" = "$3" ]; then echo "    $1 $3 cached"; return; fi
  rm -rf "$dest"
  git -c advice.detachedHead=false clone -q --depth 1 --filter=blob:none --sparse --branch "$3" "$2" "$dest"
  git -C "$dest" sparse-checkout set "$4"
  echo "$3" > "$dest/.ref"
  echo "    $1 $3"
}
mkdir -p "$REPO_ROOT/.charts"
fetch litellm https://github.com/BerriAI/litellm.git "$LITELLM_CHART_REF" litellm/deploy/helm/litellm
fetch bifrost https://github.com/maximhq/bifrost.git "$BIFROST_CHART_REF" helm-charts/bifrost
