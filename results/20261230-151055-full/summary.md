| Scenario | bifrost | litellm |
|---|---|---|
| Chat routed to the model | pass | pass |
| Failover to a healthy model | pass | pass |
| MCP read tool called | pass | pass |
| MCP tools listed | pass | pass |
| Model outside the key's list blocked | pass | pass |
| No tools added to a plain chat | pass | pass |
| Per-key request limit enforced | pass | pass |
| Unknown key rejected | pass | pass |
| Write tool call blocked at the gateway | pass | pass |
| Write tools hidden from restricted key | pass | pass |

| Rate | Gateway | p50 ms | p99 ms | Added p50 | Added p99 | Failed |
|---|---|---|---|---|---|---|
| 10/s | bifrost | 56.03 | 62.79 | 1.94 | 1.5 | 0 of 900 |
| 10/s | direct | 54.09 | 61.29 | - | - | 0 of 900 |
| 10/s | litellm | 70.07 | 78.9 | 15.98 | 17.61 | 0 of 900 |
| 50/s | bifrost | 55.18 | 59.85 | 1.09 | 2.45 | 0 of 4500 |
| 50/s | direct | 54.09 | 57.4 | - | - | 0 of 4500 |
| 50/s | litellm | 69.44 | 104.73 | 15.35 | 47.33 | 0 of 4500 |
| 75/s | bifrost | 54.56 | 58.59 | 1.15 | 2.16 | 0 of 6750 |
| 75/s | direct | 53.41 | 56.43 | - | - | 0 of 6750 |
| 75/s | litellm | 66.21 | 243.82 | 12.8 | 187.39 | 0 of 6750 |
| 100/s | bifrost | 53.97 | 57.12 | 0.93 | 1.67 | 0 of 9000 |
| 100/s | direct | 53.04 | 55.45 | - | - | 0 of 9000 |
| 100/s | litellm | 1527.29 | 5028.61 | 1474.25 | 4973.16 | 0 of 9000 |
| 200/s | bifrost | 52.79 | 55.36 | 0.62 | 1.45 | 0 of 18000 |
| 200/s | direct | 52.17 | 53.91 | - | - | 0 of 18000 |
| 200/s | litellm | 2494.12 | 28976.72 | 2441.95 | 28922.81 | 8022 of 18000 |

| Workload | Peak CPU | Peak memory (kubectl top) | Samples |
|---|---|---|---|
| bifrost | 274m | 471 Mi | 190 |
| litellm | 1057m | 1100 Mi | 190 |
| postgres | 29m | 184 Mi | 190 |

| Workload | Peak process memory | Peak file cache | Samples |
|---|---|---|---|
| bifrost | 286 Mi | 199 Mi | 190 |
| litellm | 1083 Mi | 0 Mi | 190 |
| postgres | 79 Mi | 94 Mi | 190 |
