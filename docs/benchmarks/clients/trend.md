# clients: the trend

Transactions per second: more is better. The first line is [PostgreSQL's reference](postgres.md), and below it are all runs of Tenax, the oldest first. `testkit bench` writes this page.

| | reads by key, 1 client | reads by key, 8 clients | reads by key, 32 clients | inserts of one row, 1 client | inserts of one row, 8 clients | inserts of one row, 32 clients |
|---|---|---|---|---|---|---|
| **PostgreSQL** | **10101** | **68878** | **167774** | **2632** | **12362** | **31748** |
| [2026-12-26T0815-5e56dfdc942d](runs/2026-12-26T0815-5e56dfdc942d.md) | 707 | 5401 | 10106 | 264 | 1955 | 4423 |
| [2026-12-26T1054-6f1ced8a234c](runs/2026-12-26T1054-6f1ced8a234c.md) | 814 | 6007 | 10211 | 301 | 1893 | 4332 |
| [2026-12-26T1250-f81bdfb72c60](runs/2026-12-26T1250-f81bdfb72c60.md) | 889 | 5527 | 10732 | 333 | 2080 | 4611 |
| [2026-12-26T1604-391c228607a9](runs/2026-12-26T1604-391c228607a9.md) | 1234 | 6182 | 16823 | 384 | 2031 | 5226 |

Processor time of the Tenax server per transaction, in milliseconds: less is better. Runs from before it was measured have empty cells.

| | reads by key, 1 client | reads by key, 8 clients | reads by key, 32 clients | inserts of one row, 1 client | inserts of one row, 8 clients | inserts of one row, 32 clients |
|---|---|---|---|---|---|---|
| [2026-12-26T0815-5e56dfdc942d](runs/2026-12-26T0815-5e56dfdc942d.md) |  |  |  |  |  |  |
| [2026-12-26T1054-6f1ced8a234c](runs/2026-12-26T1054-6f1ced8a234c.md) | 0.91 | 0.57 | 0.56 | 1.42 | 0.95 | 0.82 |
| [2026-12-26T1250-f81bdfb72c60](runs/2026-12-26T1250-f81bdfb72c60.md) | 0.86 | 0.60 | 0.52 | 1.42 | 0.84 | 0.76 |
| [2026-12-26T1604-391c228607a9](runs/2026-12-26T1604-391c228607a9.md) | 0.61 | 0.43 | 0.46 | 1.05 | 0.74 | 0.87 |
