# filters: the trend

The median in milliseconds: less is better. The first line is [PostgreSQL's reference](postgres.md), and below it are all runs of Tenax, the oldest first. `testkit bench` writes this page.

| | a filter that finds one row | a filter that finds half of the table | a text pattern that finds one row in 100 | the first match, near the end of the table | the first 10 rows in another order | the whole table in another order |
|---|---|---|---|---|---|---|
| **PostgreSQL** | **6.69** | **25.19** | **17.64** | **6.35** | **12.16** | **76.98** |
| [2026-12-26T0815-5e56dfdc942d](runs/2026-12-26T0815-5e56dfdc942d.md) | 148.08 | 237.49 | 174.88 | 547.64 | 174.68 | 486.89 |
| [2026-12-26T1054-6f1ced8a234c](runs/2026-12-26T1054-6f1ced8a234c.md) | 145.95 | 217.60 | 180.35 | 146.77 | 179.38 | 462.49 |
| [2026-12-26T1250-f81bdfb72c60](runs/2026-12-26T1250-f81bdfb72c60.md) | 174.45 | 251.77 | 198.33 | 151.93 | 188.51 | 487.69 |
| [2026-12-26T1604-391c228607a9](runs/2026-12-26T1604-391c228607a9.md) | 59.52 | 127.28 | 105.80 | 59.82 | 59.55 | 285.23 |
