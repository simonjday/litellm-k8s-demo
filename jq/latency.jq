# result.json -> median across rounds, and the latency added over the direct leg
def median: sort | if length == 0 then null elif length % 2 == 1 then .[length/2|floor] else (.[length/2-1] + .[length/2]) / 2 end;
def ms: if . == null then "n/a" else (. * 100 | round / 100 | tostring) end;
(.load | group_by([.rate, .gateway]) | map({
  rate: .[0].rate, gateway: .[0].gateway,
  p50: (map(.p50 | select(. != null)) | median), p99: (map(.p99 | select(. != null)) | median),
  sent: (map(.sent) | add), ok: (map(.ok) | add)})) as $r
| "| Rate | Gateway | p50 ms | p99 ms | Added p50 | Added p99 | Failed |",
  "|---|---|---|---|---|---|---|",
  ($r[] | . as $x | ($r[] | select(.gateway == "direct" and .rate == $x.rate)) as $d
   | "| \(.rate)/s | \(.gateway) | \(.p50|ms) | \(.p99|ms) | "
     + (if .gateway == "direct" then "- | -" else
         "\(if .p50 == null then null else .p50 - $d.p50 end | ms) | \(if .p99 == null then null else .p99 - $d.p99 end | ms)" end)
     + " | \(.sent - .ok) of \(.sent) |")
