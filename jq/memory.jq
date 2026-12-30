# memory.csv (epoch,workload,anon bytes,file bytes) -> memory each process really holds
def mi: . / 1048576 | round;
[inputs | split(",") | select(length == 4) | {w: .[1], anon: (.[2] | tonumber), file: (.[3] | tonumber)}]
| "| Workload | Peak process memory | Peak file cache | Samples |", "|---|---|---|---|",
  (group_by(.w)[] | "| \(.[0].w) | \(map(.anon) | max | mi) Mi | \(map(.file) | max | mi) Mi | \(length) |")
