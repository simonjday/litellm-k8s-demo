"""OpenAI-compatible mock. Fixed delay, so any extra latency belongs to the gateway.

/v1/chat/completions       answers after DELAY_MS
/dead/v1/chat/completions  answers 503 at once (used by the failover test)
"""
import asyncio, json, os, time

DELAY = int(os.environ.get("DELAY_MS", "50")) / 1000
PORT = int(os.environ.get("PORT", "8000"))


def response(status, body):
    data = json.dumps(body).encode()
    head = f"HTTP/1.1 {status}\r\nContent-Type: application/json\r\nContent-Length: {len(data)}\r\n\r\n"
    return head.encode() + data


async def handle(reader, writer):
    try:
        while True:
            head = await reader.readuntil(b"\r\n\r\n")
            lines = head.decode("latin1").split("\r\n")
            path = lines[0].split(" ")[1].split("?")[0]
            headers = {k.lower(): v.strip() for k, _, v in (l.partition(":") for l in lines[1:] if l)}
            if "chunked" in headers.get("transfer-encoding", ""):
                body = b""
                while size := int((await reader.readline()).split(b";")[0], 16):
                    body += (await reader.readexactly(size + 2))[:-2]
                await reader.readline()
            else:
                body = await reader.readexactly(int(headers.get("content-length", 0)))
            if path == "/health":
                out = response("200 OK", {"ok": True})
            elif path.startswith("/dead"):
                out = response("503 Service Unavailable", {"error": {"message": "mock outage", "type": "server_error"}})
            elif path.endswith("/chat/completions"):
                await asyncio.sleep(DELAY)
                req = json.loads(body or b"{}")
                out = response("200 OK", {
                    "id": "chatcmpl-mock", "object": "chat.completion", "created": int(time.time()),
                    "model": req.get("model", "mock"),
                    "choices": [{"index": 0, "finish_reason": "stop",
                                 "message": {"role": "assistant", "content": f"mock reply, tools={len(req.get('tools') or [])}"}}],
                    "usage": {"prompt_tokens": 20, "completion_tokens": 5, "total_tokens": 25}})
            else:
                out = response("404 Not Found", {"error": {"message": path}})
            writer.write(out)
            await writer.drain()
    except (asyncio.IncompleteReadError, ConnectionError):
        pass
    finally:
        writer.close()


async def main():
    server = await asyncio.start_server(handle, "0.0.0.0", PORT, backlog=2048)
    async with server:
        await server.serve_forever()

if __name__ == "__main__":
    asyncio.run(main())
