# After v1.0: built-in versions of 20 popular extensions

Record: [ADR-0041](../decisions/0041-built-in-extensions.md)

Tenax never loads C extension modules. `CREATE EXTENSION <name>` enables a built-in Blood implementation with the same SQL names, types, operators and errors, checked against the real extension in the PostgreSQL oracle container. Until then, `CREATE EXTENSION` for these names raises `0A000` and says the extension is planned.

`btree_gin` is the one that [comes earlier](../choices.md#btree_gin-before-the-other-extensions), with the GIN indexes in [Milestone 11.3](../plan/milestone-11.3.md).

| Group | Extensions | Notes |
|---|---|---|
| 1. Functions and types | `uuid-ossp`, `pgcrypto`, `pg_trgm`, `citext`, `unaccent`, `hstore`, `ltree`, `btree_gin`, `fuzzystrmatch`, `intarray`, `tablefunc`, `moddatetime` | Start here. Support the B-tree and GIN operator classes; GiST ones wait for the GiST index family. `pgcrypto` uses `std.crypto`, which is unaudited. |
| 2. Server features | `pg_stat_statements`, `pg_cron`, `pgaudit`, `pg_partman`, `hypopg`, `postgres_fdw`, `pgmq` | `pg_cron` needs a leader lease so each job runs once across all SQL nodes. `pg_stat_statements` must combine statistics from all nodes. `pgmq` relies on `SKIP LOCKED`, so it needs [long-transactions.md](long-transactions.md) or its own claim protocol. |
| 3. Vector search | `pgvector` | Exact search first. Approximate indexes (HNSW, IVFFlat) over a distributed key-value store are a separate research task. |

**How the list was chosen:** Neon's published install counts, Datadog's State of Postgres 2026 (production databases) and the State of PostgreSQL surveys. `ltree` is an owner request. `btree_gin`, `fuzzystrmatch`, `intarray`, `tablefunc`, `moddatetime` and `pgmq` are judgement picks: small, useful, and in place of popular extensions that do not fit. Left out: PostGIS, TimescaleDB and Citus (too large), and `pg_repack` and `pglogical` (little use on FDB storage).

## An experiment: extensions compiled to WebAssembly

Writing every extension again limits us to a short list. An experiment shall show whether Tenax can also run the C code of an extension, compiled to *WebAssembly*: a format for programs that run in a sandbox with memory of their own. It can begin when users can create functions ([Milestone 12.1](../plan/milestone-12.1.md)). Nothing waits for it, and ADR-0041 holds until the owner decides otherwise.

* **Why WebAssembly and not C modules:** an extension that crashes or writes to wrong addresses ends its own call and not the server, and one that never ends can be stopped.
* **What to try:** `citext` and `pg_trgm` without its index parts. Both are on the list above, so a built-in version can be compared with them.
* **What Tenax must offer:** the internal functions of PostgreSQL that an extension calls, for memory, errors, values and calls of other functions.
* **What it cannot bring:** extensions that change PostgreSQL's storage, planner or executor.

It shall answer these questions:

1. Do the extension's own regression tests pass with its C code unchanged?
2. How many of PostgreSQL's internal functions does each extension need, and how many of them does the second one share with the first?
3. What does one call cost, compared with the same function written in Blood?
4. Which WebAssembly runtime fits? One in C would be a fourth package that calls C code, against [ADR-0042](../decisions/0042-three-ffi-packages.md).

## Sources

* Neon, The 10 Most Popular Postgres Extensions: https://neon.com/blog/ten-most-popular-postgres-extensions
* Datadog, State of Postgres 2026: https://www.datadoghq.com/state-of-postgres/
