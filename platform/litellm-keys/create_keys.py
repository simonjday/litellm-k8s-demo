"""Create or update LiteLLM virtual keys. They live in Postgres, not in config.yaml."""
import json, os, pathlib, urllib.error, urllib.request

BASE = os.environ["LITELLM_URL"]
SPEC = pathlib.Path(__file__).with_name("keys.json")


def call(path, body):
    req = urllib.request.Request(BASE + path, json.dumps(body).encode(), {
        "Content-Type": "application/json", "Authorization": "Bearer " + os.environ["LITELLM_MASTER_KEY"]})
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            return r.status, r.read().decode()
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode()


for spec in json.loads(SPEC.read_text()):
    body = {k: v for k, v in spec.items() if k != "env"} | {"key": os.environ[spec["env"]]}
    status, text = call("/key/update", body)
    if status != 200:
        status, text = call("/key/generate", body)
    print(spec["key_alias"], status)
    if status != 200:
        raise SystemExit(text[:800])
