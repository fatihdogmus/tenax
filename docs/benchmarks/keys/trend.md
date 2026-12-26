# keys: the trend

The median in milliseconds: less is better. The first line is [PostgreSQL's reference](postgres.md), and below it are all runs of Tenax, the oldest first. `testkit bench` writes this page.

| | one row by its key | 100 rows next to each other | a tenth of the table, by a range of keys | the first row in key order | the last row in key order | the whole table |
|---|---|---|---|---|---|---|
| **PostgreSQL** | **0.20** | **0.27** | **7.46** | **0.21** | **0.20** | **41.13** |
| [2026-12-26T0815-5e56dfdc942d](runs/2026-12-26T0815-5e56dfdc942d.md) | 2.26 | 2.26 | 38.29 | 2.78 | 2.21 | 360.32 |
| [2026-12-26T1054-6f1ced8a234c](runs/2026-12-26T1054-6f1ced8a234c.md) | 1.78 | 2.02 | 35.58 | 1.37 | 1.31 | 317.56 |
| [2026-12-26T1250-f81bdfb72c60](runs/2026-12-26T1250-f81bdfb72c60.md) | 1.45 | 1.89 | 33.92 | 1.68 | 1.47 | 338.98 |
| [2026-12-26T1604-391c228607a9](runs/2026-12-26T1604-391c228607a9.md) | 1.23 | 1.57 | 23.40 | 1.37 | 1.33 | 251.34 |
