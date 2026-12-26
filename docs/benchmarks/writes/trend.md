# writes: the trend

The median in milliseconds: less is better. The first line is [PostgreSQL's reference](postgres.md), and below it are all runs of Tenax, the oldest first. `testkit bench` writes this page.

| | insert one row | insert 1,000 rows with one statement | insert 100 rows one by one in a transaction | delete 1,000 rows by a range of keys |
|---|---|---|---|---|
| **PostgreSQL** | **0.48** | **5.60** | **2.30** | **1.27** |
| [2026-12-26T0815-5e56dfdc942d](runs/2026-12-26T0815-5e56dfdc942d.md) | 5.72 | 42.98 | 53.29 | 19.21 |
| [2026-12-26T1054-6f1ced8a234c](runs/2026-12-26T1054-6f1ced8a234c.md) | 4.53 | 42.96 | 50.74 | 19.35 |
| [2026-12-26T1250-f81bdfb72c60](runs/2026-12-26T1250-f81bdfb72c60.md) | 4.49 | 36.14 | 36.93 | 17.59 |
| [2026-12-26T1604-391c228607a9](runs/2026-12-26T1604-391c228607a9.md) | 3.27 | 33.97 | 36.30 | 16.92 |
