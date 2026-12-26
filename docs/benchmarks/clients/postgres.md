# clients: the reference of PostgreSQL

Every run of Tenax is compared with these values. They stay until `testkit bench --new-reference` replaces them, which writes this page.

| Work | Transactions per second | p50, p95, p99 in ms |
|---|---|---|
| reads by key, 1 client | 10101 | 0.09, 0.15, 0.21 |
| reads by key, 8 clients | 68878 | 0.11, 0.17, 0.29 |
| reads by key, 32 clients | 167774 | 0.15, 0.30, 0.52 |
| inserts of one row, 1 client | 2632 | 0.36, 0.52, 0.71 |
| inserts of one row, 8 clients | 12362 | 0.61, 0.93, 1.19 |
| inserts of one row, 32 clients | 31748 | 0.94, 1.43, 1.79 |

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
