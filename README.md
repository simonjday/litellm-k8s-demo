# litellm-k8s-demo

LiteLLM and Bifrost side by side on a dedicated colima VM, tested by one harness.
Companion to [bifrost-k8s-demo](https://github.com/simonjday/bifrost-k8s-demo).

```text
colima profile "gateway-bench" (k3s), namespace gateway-bench

                    +--> Bifrost (SQLite) --+--> mock-llm (fixed 50 ms)
bench Job ----------+--> LiteLLM (Postgres) +--> kubernetes-mcp-server (read-only RBAC)
                    +--> mock-llm directly (baseline)
```

Deployed with Helm and Kustomize. No Argo CD, no Gitea.

## Run it

Needs `colima`, `kubectl`, `helm`, `jq`, `git`, `openssl`. The VM takes 6 CPUs and 12 GB by default.

```bash
./tests/selftest.sh
./scripts/up.sh
./scripts/bench.sh quick
./scripts/bench.sh
./scripts/down.sh
```

`selftest.sh` needs no cluster. `bench.sh quick` takes a couple of minutes; the full run about 30 minutes.
Override the VM size with `CPUS=4 MEM=8 ./scripts/up.sh`. `down.sh` stops the VM; `down.sh --delete` destroys it and its data.

The profile is separate from your default colima VM, and every command names its context, so other clusters aren't touched.

## Dashboards

Run each port-forward in its own terminal.

```bash
kubectl --context colima-gateway-bench port-forward svc/bifrost 8080:8080
kubectl --context colima-gateway-bench port-forward svc/litellm 4000:4000
```

Bifrost: http://localhost:8080, user `admin`. LiteLLM: http://localhost:4000/ui, user `admin`. Passwords:

```bash
kubectl --context colima-gateway-bench get secret bifrost-admin -o jsonpath='{.data.password}' | base64 -d
kubectl --context colima-gateway-bench get secret litellm-master-key-secret -o jsonpath='{.data.master-key}' | base64 -d
```

## What it checks

| Scenario | Passes when |
|---|---|
| Chat routed to the model | HTTP 200 |
| No tools added to a plain chat | The model receives no tool definitions |
| Unknown key rejected | HTTP 400, 401 or 403 |
| Model outside the key's list blocked | Allowed model works, the other is refused |
| Per-key request limit enforced | 5 a minute allowed, the eighth request gets 429 |
| Failover to a healthy model | Fails alone, succeeds 20 of 20 with a fallback |
| MCP tools listed | A write tool is visible to the full key |
| MCP read tool called | Pods listed through the gateway |
| Write tools hidden from restricted key | No `pods_delete` in its tool list |
| Write tool call blocked at the gateway | Refused without Kubernetes being asked |

The delete test names a pod that doesn't exist, and the MCP server's RBAC is read-only. Nothing can be deleted.

Then load at 10, 50, 75, 100 and 200 requests a second, 30 seconds each, three rounds, rotating the order. Latency counts from when each request was due.

Output in `results/<timestamp>-<mode>/`: `summary.md`, `result.json`, `top.csv`, `memory.csv`, `run.log`, `environment.txt`.

Use `memory.csv` for memory comparisons. `kubectl top` can include file cache the kernel would give back, and Bifrost's SQLite request log produces a lot of it.

## Fairness, and its limits

- Same CPU and memory limits (2 CPU, 4 GiB), one replica each, zero retries on both.
- Bifrost's automatic MCP tool injection is off, because LiteLLM doesn't do it. It's on by default.
- LiteLLM runs one worker, as its docs advise for Kubernetes. More pods would raise its throughput.
- Each uses its natural store: SQLite for Bifrost, Postgres for LiteLLM. Postgres is listed separately in the resource table.
- Everything shares one laptop. Results show direction, not capacity.
- Not covered: streaming, real models, semantic caching, multi-replica.

## Layout

| Path | Contents |
|---|---|
| `versions.env` | Every pinned gateway version |
| `values/` | Helm values for both gateways |
| `platform/support/` | Postgres, mock model, Kubernetes MCP server |
| `platform/litellm-keys/` | Job that creates LiteLLM's virtual keys |
| `bench/` | Harness, with `quick` and `full` overlays |
| `jq/` | Report filters |
| `tests/` | Harness self-test, Bifrost values check |

## Security

- Keys are generated in the cluster by `scripts/secrets.sh`. None are in Git.
- LiteLLM 1.82.7, 1.82.8 and 1.107.0 were malicious releases. Check a version's age and advisories before changing `versions.env`.
- Image tags can be moved. For anything beyond a throwaway lab, pin by digest.
- Lab settings only: single Postgres, no TLS, no network policy.
