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

## Sources

* Neon, The 10 Most Popular Postgres Extensions: https://neon.com/blog/ten-most-popular-postgres-extensions
* Datadog, State of Postgres 2026: https://www.datadoghq.com/state-of-postgres/
