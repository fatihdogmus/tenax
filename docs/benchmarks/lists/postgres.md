# lists: the reference of PostgreSQL

Every run of Tenax is compared with these values. They stay until `testkit bench --new-reference` replaces them, which writes this page.

| Statement | Milliseconds: median (least to most) | Rows | Runs |
|---|---|---|---|
| 10 keys in a list | 0.23 (0.14 to 0.81) | 10 | 30 |
| 1,000 keys in a list | 2.48 (2.12 to 6.43) | 1000 | 30 |
| 10,000 keys in a list | 21.13 (19.65 to 31.14) | 10000 | 30 |
| 10,000 values in a list, no key | 24.31 (20.83 to 35.90) | 10000 | 30 |
| every key of the table in a list | 148.71 (136.09 to 217.65) | 100000 | 30 |

## The statements

Long ones are cut.

* 10 keys in a list: `SELECT * FROM bench_rows WHERE id IN (1, 7920, 15839, 23758, 31677, 39596, 47515, 55434, 63353, 71272)`
* 1,000 keys in a list: `SELECT * FROM bench_rows WHERE id IN (1, 7920, 15839, 23758, 31677, 39596, 47515, 55434, 63353, 71272, 79191, 87110, 95029, 2948, 10867, 18786, 26705, 34624, 42`
* 10,000 keys in a list: `SELECT * FROM bench_rows WHERE id IN (1, 7920, 15839, 23758, 31677, 39596, 47515, 55434, 63353, 71272, 79191, 87110, 95029, 2948, 10867, 18786, 26705, 34624, 42`
* 10,000 values in a list, no key: `SELECT * FROM bench_rows WHERE shuffled IN (0, 7919, 15838, 23757, 31676, 39595, 47514, 55433, 63352, 71271, 79190, 87109, 95028, 2947, 10866, 18785, 26704, 346`
* every key of the table in a list: `SELECT * FROM bench_rows WHERE id IN (1, 7920, 15839, 23758, 31677, 39596, 47515, 55434, 63353, 71272, 79191, 87110, 95029, 2948, 10867, 18786, 26705, 34624, 42`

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
