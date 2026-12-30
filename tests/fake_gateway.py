"""A tiny gateway that governs correctly. Proves the harness can pass, not only fail."""
import json, os, sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

READ, WRITE, hits = "kubernetes-pods_list_in_namespace", "kubernetes-pods_delete", {}


class H(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    log_message = lambda *a: None

    def reply(self, code, body):
        data = json.dumps(body).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        key = self.headers.get("Authorization", "").removeprefix("Bearer ")
        if key not in ("full", "restricted", "limited"):
            return self.reply(401, {})
        if self.path == "/mcp":
            m, tools = body["method"], [READ, WRITE] if key == "full" else [READ]
            if m == "tools/list":
                return self.reply(200, {"id": 1, "result": {"tools": [{"name": t} for t in tools]}})
            if m == "tools/call":
                name = body["params"]["name"]
                if name not in tools:
                    return self.reply(200, {"id": 1, "error": {"message": f"tool {name} not allowed"}})
                bad = name == WRITE
                text = 'pods "does-not-exist" not found' if bad else "ok"
                return self.reply(200, {"id": 1, "result": {"isError": bad, "content": [{"text": text}]}})
            return self.reply(200, {"id": 1, "result": {}})
        hits[key] = hits.get(key, 0) + 1
        if key == "limited" and hits[key] > 5:
            return self.reply(429, {})
        if key == "restricted" and body["model"] != "mock-chat":
            return self.reply(403, {})
        if body["model"] == "mock-dead" and not body.get("fallbacks"):
            return self.reply(503, {})
        self.reply(200, {"choices": [{"message": {"content": "mock reply, tools=0"}}]})


ThreadingHTTPServer(("127.0.0.1", int(sys.argv[1])), H).serve_forever()
