# writes: the trend

The median in milliseconds: less is better. The first line is [PostgreSQL's reference](postgres.md), and below it are all runs of Tenax, the oldest first. `testkit bench` writes this page.

| | insert one row | insert 1,000 rows with one statement | insert 100 rows one by one in a transaction | delete 1,000 rows by a range of keys |
|---|---|---|---|---|
| **PostgreSQL** | **0.48** | **5.60** | **2.30** | **1.27** |
| [2026-12-26T0815-5e56dfdc942d](runs/2026-12-26T0815-5e56dfdc942d.md) | 5.72 | 42.98 | 53.29 | 19.21 |
