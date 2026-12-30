# result.json -> one row per scenario, one column per gateway
(.scenarios | map(.gateway) | unique) as $gw
| "| Scenario | \($gw | join(" | ")) |",
  "|---|\($gw | map("---|") | add)",
  (.scenarios | group_by(.scenario)[] | . as $rows
   | "| \($rows[0].scenario) | \([$gw[] as $g | ($rows[] | select(.gateway == $g) | if .pass then "pass" else "FAIL" end)] | join(" | ")) |")
