"""Check values/bifrost.yaml against the chart's own schema. Run after fetch-charts.sh."""
import json, pathlib, sys
import jsonschema, yaml

root = pathlib.Path(__file__).parents[1]
chart = pathlib.Path(sys.argv[1]) if len(sys.argv) > 1 else root / ".charts/bifrost/helm-charts/bifrost"


def merge(a, b):
    for k, v in b.items():
        a[k] = merge(a[k], v) if isinstance(v, dict) and isinstance(a.get(k), dict) else v
    return a


values = merge(yaml.safe_load((chart / "values.yaml").read_text()), yaml.safe_load((root / "values/bifrost.yaml").read_text()))
values["image"]["tag"] = "test"
errors = list(jsonschema.Draft202012Validator(json.loads((chart / "values.schema.json").read_text())).iter_errors(values))
for e in errors:
    print("/".join(map(str, e.path)), e.message[:300])
sys.exit(1 if errors else print("values/bifrost.yaml: valid"))
