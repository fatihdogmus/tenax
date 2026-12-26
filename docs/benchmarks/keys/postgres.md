# keys: the reference of PostgreSQL

Every run of Tenax is compared with these values. They stay until `testkit bench --new-reference` replaces them, which writes this page.

| Statement | Milliseconds: median (least to most) | Rows | Runs |
|---|---|---|---|
| one row by its key | 0.20 (0.12 to 1.12) | 1 | 30 |
| 100 rows next to each other | 0.27 (0.18 to 1.19) | 100 | 30 |
| a tenth of the table, by a range of keys | 7.46 (5.19 to 12.40) | 10000 | 30 |
| the first row in key order | 0.21 (0.12 to 0.90) | 1 | 30 |
| the last row in key order | 0.20 (0.14 to 0.72) | 1 | 30 |
| the whole table | 41.13 (34.43 to 51.98) | 100000 | 30 |

## The statements

Long ones are cut.

* one row by its key: `SELECT * FROM bench_rows WHERE id = 50000`
* 100 rows next to each other: `SELECT * FROM bench_rows WHERE id >= 50000 AND id < 50100`
* a tenth of the table, by a range of keys: `SELECT * FROM bench_rows WHERE id >= 25000 AND id < 35000`
* the first row in key order: `SELECT * FROM bench_rows ORDER BY id LIMIT 1`
* the last row in key order: `SELECT * FROM bench_rows ORDER BY id DESC LIMIT 1`
* the whole table: `SELECT * FROM bench_rows`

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
