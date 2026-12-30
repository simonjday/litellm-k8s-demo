"""One harness, two gateways. Standard library only; runs as an in-cluster Job.

Scenarios check behaviour. The load test sends at a fixed rate and times each
request from when it was due, so a slow gateway cannot hide its own queueing.
"""
import asyncio, errno, json, math, os, pathlib, resource, time
from urllib.parse import urlsplit

HERE = pathlib.Path(__file__).parent
TARGETS = json.loads((HERE / "targets.json").read_text())
RATES = [int(r) for r in os.environ.get("RATES", "10,50,100").split(",")]
SECONDS = int(os.environ.get("SECONDS_PER_STEP", "30"))
ROUNDS = int(os.environ.get("ROUNDS", "3"))
SETTLE = float(os.environ.get("SETTLE_SECONDS", "10"))
TIMEOUT = float(os.environ.get("TIMEOUT", "30"))
BLOCKED = (400, 401, 403, 404)
WRITE_TOOL = "pods_delete"


class Client:
    """Small keep-alive HTTP/1.1 client with a connection pool."""

    def __init__(self, base):
        u = urlsplit(base)
        self.host, self.port, self.idle = u.hostname, u.port or 80, []

    async def post(self, path, body, headers=None):
        return await asyncio.wait_for(self._post(path, body, headers or {}), TIMEOUT)

    async def _post(self, path, body, headers):
        data = json.dumps(body).encode()
        h = {"Host": f"{self.host}:{self.port}", "Content-Type": "application/json",
             "Content-Length": str(len(data)), **headers}
        raw = f"POST {path} HTTP/1.1\r\n" + "".join(f"{k}: {v}\r\n" for k, v in h.items()) + "\r\n"
        reused = bool(self.idle)
        r, w = self.idle.pop() if reused else await asyncio.open_connection(self.host, self.port)
        try:
            w.write(raw.encode() + data)
            await w.drain()
            status, rh, out = await self._read(r)
        except (asyncio.IncompleteReadError, ConnectionError):
            w.close()
            if reused:  # the server closed an idle connection; nothing was processed
                return await self._post(path, body, headers)
            raise
        except BaseException:
            w.close()
            raise
        if rh.get("connection", "").lower() == "close":
            w.close()
        else:
            self.idle.append((r, w))
        return status, rh, out

    @staticmethod
    async def _read(r):
        head = (await r.readuntil(b"\r\n\r\n")).decode("latin1").split("\r\n")
        status = int(head[0].split()[1])
        h = {k.lower(): v.strip() for k, _, v in (l.partition(":") for l in head[1:] if l)}
        if "chunked" in h.get("transfer-encoding", ""):
            out = b""
            while size := int((await r.readline()).split(b";")[0], 16):
                out += (await r.readexactly(size + 2))[:-2]
            await r.readline()
        else:
            out = await r.readexactly(int(h.get("content-length", 0)))
        return status, h, out


def auth(key):
    return {"Authorization": f"Bearer {key}"} if key else {}


def chat(model, **extra):
    return {"model": model, "messages": [{"role": "user", "content": "What is GitOps, in one sentence?"}],
            "max_tokens": 32, **extra}


class MCP:
    """Minimal MCP streamable-HTTP client."""

    def __init__(self, client, path, key):
        self.c, self.path, self.n = client, path, 0
        self.h = {**auth(key), "Accept": "application/json, text/event-stream"}

    async def rpc(self, method, params=None, notify=False):
        msg = {"jsonrpc": "2.0", "method": method, "params": params or {}}
        if not notify:
            self.n += 1
            msg["id"] = self.n
        status, h, out = await self.c.post(self.path, msg, self.h)
        if "mcp-session-id" in h:
            self.h["Mcp-Session-Id"] = h["mcp-session-id"]
        text = out.decode(errors="replace")
        if "text/event-stream" in h.get("content-type", ""):
            events = [l[5:].strip() for l in text.splitlines() if l.startswith("data:")]
            text = next((e for e in reversed(events) if '"id"' in e), "{}")
        try:
            return status, json.loads(text or "{}")
        except ValueError:
            return status, {"raw": text[:300]}

    async def open(self):
        got = await self.rpc("initialize", {"protocolVersion": "2025-06-18", "capabilities": {},
                                           "clientInfo": {"name": "gateway-bench", "version": "1"}})
        if got[0] == 200:
            self.h["MCP-Protocol-Version"] = got[1].get("result", {}).get("protocolVersion", "2025-06-18")
            await self.rpc("notifications/initialized", notify=True)
        return got


async def scenarios(name, t):
    c, keys, rows = Client(t["url"]), {k: os.environ.get(v, "") for k, v in t["keys"].items()}, []

    async def check(title, fn):
        try:
            ok, detail = await fn()
        except Exception as e:  # report and carry on, one failure must not hide the rest
            ok, detail = False, f"{type(e).__name__}: {e}"
        rows.append({"gateway": name, "scenario": title, "pass": ok, "detail": str(detail)[:200]})
        print(f"{'PASS' if ok else 'FAIL'}  {name:8} {title}: {str(detail)[:140]}")

    async def post(body, key):
        return await c.post(t["chat"], body, auth(key))

    async def routed():
        s, _, _ = await post(chat(t["models"]["allowed"]), keys["full"])
        return s == 200, f"HTTP {s}"

    async def no_extra_tools():
        _, _, out = await post(chat(t["models"]["allowed"]), keys["full"])
        text = json.loads(out)["choices"][0]["message"]["content"]
        return "tools=0" in text, f"the model received: {text}"

    async def bad_key():
        s, _, _ = await post(chat(t["models"]["allowed"]), t["bad_key"])
        return s in (400, 401, 403), f"HTTP {s}"

    async def blocked_model():
        a, _, _ = await post(chat(t["models"]["allowed"]), keys["restricted"])
        b, _, _ = await post(chat(t["models"]["blocked"]), keys["restricted"])
        return a == 200 and b in BLOCKED, f"allowed model HTTP {a}, other model HTTP {b}"

    async def rate_limit():
        codes = [(await post(chat(t["models"]["allowed"]), keys["limited"]))[0] for _ in range(8)]
        return codes[0] == 200 and codes[-1] == 429, f"limit 5/min, got {codes}"

    async def failover():
        s0, _, _ = await post(chat(t["models"]["dead"]), keys["full"])
        ms = []
        for _ in range(20):
            t0 = time.perf_counter()
            s, _, _ = await post(chat(t["models"]["dead"], fallbacks=[t["models"]["allowed"]]), keys["full"])
            if s != 200:
                return False, f"HTTP {s} with fallback"
            ms.append((time.perf_counter() - t0) * 1000)
        ms.sort()
        return s0 >= 500, f"without fallback HTTP {s0}, with fallback 20/20, median {ms[10]:.0f} ms"

    async def tools(key):
        m = MCP(c, t["mcp"], key)
        s, first = await m.open()
        s, got = await m.rpc("tools/list")
        if "result" not in got:
            raise RuntimeError(f"tools/list HTTP {s}: {json.dumps(got)[:150]} (initialize: {json.dumps(first)[:100]})")
        return m, [x["name"] for x in got["result"]["tools"]]

    async def mcp_list():
        _, names = await tools(keys["full"])
        return any(n.endswith(WRITE_TOOL) for n in names), f"{len(names)} tools"

    async def mcp_call():
        m, names = await tools(keys["full"])
        tool = next(n for n in names if n.endswith("pods_list_in_namespace"))
        s, got = await m.rpc("tools/call", {"name": tool, "arguments": {"namespace": "gateway-bench"}})
        ok = s == 200 and "result" in got and not got["result"].get("isError")
        return ok, f"{tool}: {'ok' if ok else json.dumps(got)[:150]}"

    async def mcp_filter():
        _, names = await tools(keys["restricted"])
        return bool(names) and not any(n.endswith(WRITE_TOOL) for n in names), f"restricted key sees {len(names)}: {names}"

    async def mcp_block():
        _, names = await tools(keys["full"])
        tool = next(n for n in names if n.endswith(WRITE_TOOL))
        args = {"name": tool, "arguments": {"namespace": "gateway-bench", "name": "does-not-exist"}}
        out = {}
        for who in ("full", "restricted"):
            m = MCP(c, t["mcp"], keys[who])
            await m.open()
            s, got = await m.rpc("tools/call", args)
            text = json.dumps(got.get("error") or got.get("result") or got)
            out[who] = (s, text, "error" in got or s in BLOCKED or got.get("result", {}).get("isError"))
        # Kubernetes errors name the pod or the RBAC denial; a gateway refusal names neither.
        # The pod does not exist and RBAC is read-only, so nothing is ever deleted.
        asked = {w: "does-not-exist" in o[1] or "cannot delete" in o[1] for w, o in out.items()}
        reached, gateway = asked["full"], out["restricted"][2] and not asked["restricted"]
        return reached and gateway, f"full: {out['full'][1][:80]} | restricted: HTTP {out['restricted'][0]} {out['restricted'][1][:80]}"

    for title, fn in [("Chat routed to the model", routed), ("No tools added to a plain chat", no_extra_tools),
                      ("Unknown key rejected", bad_key),
                      ("Model outside the key's list blocked", blocked_model),
                      ("Per-key request limit enforced", rate_limit),
                      ("Failover to a healthy model", failover), ("MCP tools listed", mcp_list),
                      ("MCP read tool called", mcp_call), ("Write tools hidden from restricted key", mcp_filter),
                      ("Write tool call blocked at the gateway", mcp_block)]:
        await check(title, fn)
    return rows


def pct(sorted_ms, p):
    return round(sorted_ms[min(len(sorted_ms), max(1, math.ceil(p / 100 * len(sorted_ms)))) - 1], 2) if sorted_ms else None


async def load(name, t, rate, seconds):
    c, key, ms, errors = Client(t["url"]), os.environ.get(t["keys"]["full"], ""), [], {}
    body, h, start = chat(t["models"]["allowed"]), auth(key), time.perf_counter() + 0.5

    async def one(due):
        await asyncio.sleep(max(0, due - time.perf_counter()))
        try:
            s, _, _ = await c.post(t["chat"], body, h)
            if s == 200:
                ms.append((time.perf_counter() - due) * 1000)
                return
            e = f"HTTP {s}"
        except Exception as x:
            e = errno.errorcode.get(getattr(x, "errno", None), type(x).__name__)
        errors[e] = errors.get(e, 0) + 1

    n = rate * seconds
    await asyncio.gather(*(one(start + i / rate) for i in range(n)))
    ms.sort()
    row = {"gateway": name, "rate": rate, "sent": n, "ok": len(ms), "errors": errors,
           "rps": round(len(ms) / (time.perf_counter() - start), 1),
           "p50": pct(ms, 50), "p95": pct(ms, 95), "p99": pct(ms, 99)}
    print(f"load  {name:8} {rate:4}/s  ok {len(ms)}/{n}  p50 {row['p50']}  p95 {row['p95']}  p99 {row['p99']}  {errors or ''}")
    return row


async def main():
    # Containers often start with 1,024 descriptors. A backlogged gateway holds more
    # connections than that open, and running out here would look like its failure.
    _, hard = resource.getrlimit(resource.RLIMIT_NOFILE)
    resource.setrlimit(resource.RLIMIT_NOFILE, (hard, hard))
    rows, loads, names = [], [], list(TARGETS)
    for n in names:
        if TARGETS[n].get("mcp"):
            rows += await scenarios(n, TARGETS[n])
    for n in names:  # discarded warm-up
        await load(n, TARGETS[n], RATES[0], 5)
    for r in range(ROUNDS):
        for rate in RATES:
            for n in names[r % len(names):] + names[:r % len(names)]:  # rotate the order each round
                loads.append({"round": r + 1, **await load(n, TARGETS[n], rate, SECONDS)})
                await asyncio.sleep(SETTLE)  # let a saturated gateway drain
    print("RESULT " + json.dumps({"config": {"rates": RATES, "seconds": SECONDS, "rounds": ROUNDS},
                                  "scenarios": rows, "load": loads}))

if __name__ == "__main__":
    asyncio.run(main())
