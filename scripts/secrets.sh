#!/usr/bin/env bash
# Generate credentials in the cluster. Nothing is written to the repo.
. "$(dirname "$0")/lib.sh"
rnd() { openssl rand -hex 24; }

# Checked on its own, so rigs created before this secret existed pick it up.
if ! k get secret bifrost-admin >/dev/null 2>&1; then
  k create secret generic bifrost-admin --from-literal=username=admin --from-literal=password="Aa1!$(rnd)"
fi
if k get secret gateway-keys >/dev/null 2>&1; then
  echo "    secrets exist, keeping them"
  exit 0
fi
# Clear leftovers from an interrupted first run.
k delete secret postgres-auth litellm-master-key-secret litellm-salt bifrost-encryption-key --ignore-not-found >/dev/null
k create secret generic postgres-auth --from-literal=username=litellm --from-literal=password="$(rnd)"
k create secret generic litellm-master-key-secret --from-literal=master-key="sk-$(rnd)"
k create secret generic litellm-salt --from-literal=LITELLM_SALT_KEY="sk-$(rnd)"
k create secret generic bifrost-encryption-key --from-literal=encryption-key="$(openssl rand -base64 32)"
# Created last: its presence marks the set as complete.
k create secret generic gateway-keys \
  --from-literal=LITELLM_KEY_FULL="sk-$(rnd)" \
  --from-literal=LITELLM_KEY_RESTRICTED="sk-$(rnd)" \
  --from-literal=LITELLM_KEY_LIMITED="sk-$(rnd)" \
  --from-literal=BIFROST_KEY_FULL="sk-bf-$(rnd)" \
  --from-literal=BIFROST_KEY_RESTRICTED="sk-bf-$(rnd)" \
  --from-literal=BIFROST_KEY_LIMITED="sk-bf-$(rnd)"
