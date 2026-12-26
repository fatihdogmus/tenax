# writes: the reference of PostgreSQL

Every run of Tenax is compared with these values. They stay until `testkit bench --new-reference` replaces them, which writes this page.

| Statement | Milliseconds: median (least to most) | Rows | Runs |
|---|---|---|---|
| insert one row | 0.48 (0.37 to 1.66) | 0 | 30 |
| insert 1,000 rows with one statement | 5.60 (4.57 to 7.33) | 0 | 30 |
| insert 100 rows one by one in a transaction | 2.30 (1.90 to 3.80) | 0 | 30 |
| delete 1,000 rows by a range of keys | 1.27 (1.08 to 2.42) | 0 | 30 |

## The statements

Long ones are cut.

* insert one row: `INSERT INTO bench_written VALUES (0, 'row 0, written by the benchmark')`
* insert 1,000 rows with one statement: `INSERT INTO bench_written VALUES (1000000, 'row 1000000, written by the benchmark'), (1000001, 'row 1000001, written by the benchmark'), (1000002, 'row 1000002,`
* insert 100 rows one by one in a transaction: `BEGIN; INSERT INTO bench_written VALUES (2000000, 'row 2000000, written by the benchmark'); INSERT INTO bench_written VALUES (2000001, 'row 2000001, written by `
* delete 1,000 rows by a range of keys: `DELETE FROM bench_written WHERE id >= 3000000 AND id <= 3000999`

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
