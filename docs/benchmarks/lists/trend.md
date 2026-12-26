# lists: the trend

The median in milliseconds: less is better. The first line is [PostgreSQL's reference](postgres.md), and below it are all runs of Tenax, the oldest first. `testkit bench` writes this page.

| | 10 keys in a list | 1,000 keys in a list | 10,000 keys in a list | 10,000 values in a list, no key | every key of the table in a list |
|---|---|---|---|---|---|
| **PostgreSQL** | **0.23** | **2.48** | **21.13** | **24.31** | **148.71** |
| [2026-12-26T0815-5e56dfdc942d](runs/2026-12-26T0815-5e56dfdc942d.md) | 167.20 | 2368.45 | 22363.24 | 22221.88 | 144548.38 |
| [2026-12-26T1054-6f1ced8a234c](runs/2026-12-26T1054-6f1ced8a234c.md) | 1.75 | 22.24 | 227.66 | 228.11 | 822.50 |
| [2026-12-26T1250-f81bdfb72c60](runs/2026-12-26T1250-f81bdfb72c60.md) | 2.03 | 26.31 | 233.81 | 242.34 | 767.91 |
| [2026-12-26T1604-391c228607a9](runs/2026-12-26T1604-391c228607a9.md) | 1.44 | 25.10 | 229.79 | 142.99 | 607.82 |
