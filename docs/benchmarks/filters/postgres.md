# filters: the reference of PostgreSQL

Every run of Tenax is compared with these values. They stay until `testkit bench --new-reference` replaces them, which writes this page.

| Statement | Milliseconds: median (least to most) | Rows | Runs |
|---|---|---|---|
| a filter that finds one row | 6.69 (5.24 to 8.81) | 1 | 30 |
| a filter that finds half of the table | 25.19 (21.69 to 30.46) | 50000 | 30 |
| a text pattern that finds one row in 100 | 17.64 (15.72 to 27.09) | 1000 | 30 |
| the first match, near the end of the table | 6.35 (4.74 to 9.61) | 1 | 30 |
| the first 10 rows in another order | 12.16 (9.16 to 15.05) | 10 | 30 |
| the whole table in another order | 76.98 (67.92 to 94.34) | 100000 | 30 |

## The statements

Long ones are cut.

* a filter that finds one row: `SELECT * FROM bench_rows WHERE shuffled = 50000`
* a filter that finds half of the table: `SELECT * FROM bench_rows WHERE shuffled < 50000`
* a text pattern that finds one row in 100: `SELECT * FROM bench_rows WHERE name LIKE '%77 of the benchmark%'`
* the first match, near the end of the table: `SELECT * FROM bench_rows WHERE shuffled = 20810 LIMIT 1`
* the first 10 rows in another order: `SELECT * FROM bench_rows ORDER BY shuffled LIMIT 10`
* the whole table in another order: `SELECT * FROM bench_rows ORDER BY shuffled`

## How it was run

In the same run as Tenax at the commit below, [with these steps](README.md).

| | |
|---|---|
| Commit | `5e56dfdc942d` |
| Command | `testkit bench --tenax testkit/out/tenax` |
| Processor | 32 × AMD EPYC 7742 64-Core Processor |
| Memory | 63736216 kB |
| Load of the machine before the run | 4.42 |
| Rows, rounds, seconds with many clients | 100000, 3, 10 |
| Tenax | one server with its default settings, on the same machine |
| FoundationDB | FoundationDB 8.0 (v8.0.1), one process, `memory` engine with 4096 MiB for data, one copy |
| PostgreSQL | 18.6 in a container with its default settings (`fsync` on), on the same machine and disk |
