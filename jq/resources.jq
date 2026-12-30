# top.csv (epoch,pod,cpu,memory) -> peak per workload
def cpu: if endswith("m") then rtrimstr("m") | tonumber else tonumber * 1000 end;
def mem: if endswith("Gi") then (rtrimstr("Gi") | tonumber * 1024) elif endswith("Mi") then rtrimstr("Mi") | tonumber else 0 end;
[inputs | split(",") | select(length == 4 and (.[1] | test("keys|migration") | not))
 | {app: (.[1] | capture("^(?<a>bifrost|litellm|postgres)").a? // empty), cpu: (.[2] | cpu), mem: (.[3] | mem)}]
| "| Workload | Peak CPU | Peak memory (kubectl top) | Samples |", "|---|---|---|---|",
  (group_by(.app)[] | "| \(.[0].app) | \(map(.cpu) | max)m | \(map(.mem) | max) Mi | \(length) |")
