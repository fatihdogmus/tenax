<p align="center">
  <img src="docs/assets/banner.svg" alt="Tenax: PostgreSQL outside, FoundationDB inside. Distributed SQL that holds on when machines don't." width="100%">
</p>

<p align="center">
  <img src="https://img.shields.io/badge/status-early_development-f0a63c?style=flat-square" alt="Status: early development">
  <img src="https://img.shields.io/badge/PostgreSQL-18-336791?style=flat-square&logo=postgresql&logoColor=white" alt="PostgreSQL 18">
  <img src="https://img.shields.io/badge/FoundationDB-8.0-2f7f77?style=flat-square" alt="FoundationDB 8.0">
  <a href="https://github.com/anomalyco/blood"><img src="https://img.shields.io/badge/written_in-Blood-a3262a?style=flat-square" alt="Written in Blood"></a>
  <a href="LICENSE"><img src="https://img.shields.io/badge/license-Apache--2.0-4b5b5c?style=flat-square" alt="License: Apache-2.0"></a>
</p>

<p align="center">
  <a href="#the-idea">The idea</a> ·
  <a href="#how-it-works">How it works</a> ·
  <a href="#features">Features</a> ·
  <a href="#built-to-be-broken">Testing</a> ·
  <a href="#roadmap">Roadmap</a> ·
  <a href="#known-limits">Known limits</a> ·
  <a href="docs/plan/README.md">Full plan</a>
</p>

---

**Tenax** is a distributed SQL database in the making. Your application talks to it as if it were PostgreSQL. Underneath, [FoundationDB](https://www.foundationdb.org/) keeps the data replicated, spread out and consistent.

The name is Latin for *holding fast*.

> [!WARNING]
> **For trying out only, not for data you care about.** The [server](docs/server.md) runs real SQL on a FoundationDB cluster, but there is no release yet, so you have to build it yourself. It has no TLS and no permissions: everybody who can log in may read and change everything, so keep it in a closed network. Even after v1.0 it stays "not for production" until [Blood](https://github.com/anomalyco/blood), the pre-alpha language it is written in, is ready for production too.

## The idea

One PostgreSQL server is wonderful until you outgrow it, or until it dies at 3 a.m. Tenax aims to keep the PostgreSQL you know and remove the single machine.

| | |
|---|---|
| **Use what you have** | PostgreSQL's wire protocol, SQL and error codes, so existing drivers, ORMs and `psql` should just connect. |
| **Lose a machine, keep going** | Every SQL node is identical and stores nothing. FoundationDB replaces failed storage nodes by itself. |
| **Grow without sharding** | No shard keys to choose. Add machines and the data moves on its own. |
| **The strictest isolation, always** | Every transaction is strictly serializable, across the whole cluster. |

The goal is for this to be ordinary SQL, on any number of machines:

```sql
CREATE TABLE accounts (id int PRIMARY KEY, owner text, balance numeric);

BEGIN;
UPDATE accounts SET balance = balance - 100 WHERE id = 1;
UPDATE accounts SET balance = balance + 100 WHERE id = 2;
COMMIT;
```

## How it works

```mermaid
flowchart TB
    apps["Your app, psql, any PostgreSQL driver"]
    lb["Load balancer"]
    n1["Tenax node"]
    n2["Tenax node"]
    n3["Tenax node"]
    s1[("FoundationDB")]
    s2[("FoundationDB")]
    s3[("FoundationDB")]
    s4[("FoundationDB")]
    apps -->|PostgreSQL wire protocol| lb
    lb --> n1 & n2 & n3
    n1 --> s1 & s2
    n2 --> s2 & s3
    n3 --> s3 & s4
```

Tenax nodes are identical and keep no data of their own; any of them can reach any FoundationDB node. FoundationDB replicates, splits and rebalances the data.

1. A statement arrives over PostgreSQL's own protocol and is parsed by PostgreSQL's own parser, through [`libpg_query`](https://github.com/pganalyze/libpg_query).
2. Tenax resolves names and types, plans the query and runs it, reading rows from FoundationDB as sorted keys and values.
3. Writes wait in memory until `COMMIT`, then reach FoundationDB as a single atomic transaction: all of it or none of it.

## Features

Tenax follows PostgreSQL 18. What it does not support should fail with a clear error, usually `0A000` (feature not supported). Small differences that are on purpose are listed in [PostgreSQL compatibility](docs/postgres-compatibility.md#the-session).

### Works today

| Area | What you can use |
|---|---|
| **Connecting** | PostgreSQL's wire protocol with SCRAM passwords, prepared statements and cancel requests. Tested with `psql`, `libpq`, JDBC, psycopg and tokio-postgres, and with PgBouncer |
| **Types** | Booleans, integers, floats, `numeric`, text, `bytea`, dates, times, intervals and `uuid`. `json` and `jsonb` can be stored and read back. Arrays work inside queries, but not as columns |
| **Tables** | `PRIMARY KEY`, `UNIQUE`, `NOT NULL`, `CHECK`, `DEFAULT`, `SERIAL` and `IDENTITY`; foreign keys with every action, also deferred; `ALTER TABLE`, temporary tables, inheritance, schemas, sequences and several databases |
| **Indexes** | B-tree: on several columns, unique, partial, on expressions, and with `INCLUDE` |
| **Queries** | All joins with `LATERAL`, grouping and aggregates, subqueries, `WITH RECURSIVE`, `UNION`, `INTERSECT`, `EXCEPT`, `DISTINCT ON`, regular expressions and `row_number()` |
| **Writes** | `INSERT ... ON CONFLICT`, `UPDATE ... FROM`, `DELETE ... USING`, `RETURNING` with `old` and `new`, writes inside `WITH`, `TRUNCATE`, and `COPY` as text, CSV or binary |
| **Transactions** | Strictly serializable, with savepoints, cursors, `FOR UPDATE`, `LOCK TABLE` and advisory locks. A single statement that meets a conflict is repeated for you |
| **Views and catalog** | Views for reading, `PREPARE`, `COMMENT`, `pg_catalog`, parts of `information_schema`, and `\d` in `psql` |
| **Running it** | Several identical servers behind HAProxy. Servers and storage machines can be added and removed while clients work |

### Planned

| When | What |
|---|---|
| **Phase 1** | Real applications without changes, such as [Gitea and Keycloak](docs/plan/milestone-7.1.md), an [`EXPLAIN` that says why a query is slow](docs/plan/milestone-5.6.md), and a [Helm chart and Docker Compose](docs/plan/milestone-7.4.md) to install Tenax |
| **Phase 2** | [Indexes and constraints on large tables](docs/plan/milestone-8.md) without downtime, and [spreading out write hotspots](docs/plan/milestone-9.md) |
| **Phase 3: types** | [Array columns, enums, domains, composite types, ranges, `inet`](docs/plan/milestone-11.1.md); [JSON operators and functions](docs/plan/milestone-11.2.md); [full-text search and GIN indexes](docs/plan/milestone-11.3.md); [ICU collations](docs/plan/milestone-11.4.md); [`bit`, `money`, `xml`, geometric types](docs/plan/milestone-13.2.md) |
| **Phase 3: SQL** | [Calling your own functions, procedures, `PL/pgSQL`](docs/plan/milestone-12.1.md); [triggers, rules, materialized views, writing through views, generated columns, `MERGE`](docs/plan/milestone-12.2.md); [all window functions, `GROUPING SETS`](docs/plan/milestone-12.3.md); [partitioning](docs/plan/milestone-12.4.md) |
| **Phase 3: security** | [Roles, `GRANT`, row-level security](docs/plan/milestone-13.1.md) and [TLS](docs/plan/milestone-14.1.md) |
| **Phase 3: operations** | [`ANALYZE` and planning by cost](docs/plan/milestone-13.3.md), [metrics and tracing](docs/plan/milestone-14.2.md), [backup, restore and upgrades](docs/plan/milestone-14.3.md) |
| **After v1.0** | [Long and large transactions](docs/future/long-transactions.md), locks that wait, `NOWAIT` and a real `SKIP LOCKED`; `LISTEN/NOTIFY`; logical replication; GiST, SP-GiST and BRIN indexes; [19 popular extensions, built in](docs/future/extensions.md), among them `pgcrypto`, `pg_trgm` and `pgvector` |

### Not planned

| What | Good to know |
|---|---|
| **Loading C extensions** | Popular extensions are planned as built-in versions instead |
| **PostGIS, TimescaleDB, Citus** | Too large for a built-in version |
| **`ctid`, tablespaces, replica identity** | They belong to PostgreSQL's files. In Tenax, FoundationDB stores and replicates the data |
| **Page counts and visibility maps of `VACUUM`** | The command is accepted, and there is nothing for it to clean up |
| **Two-phase commit** (`PREPARE TRANSACTION`) | Transaction managers that need it, such as XA, will not work. One ordinary transaction covers the whole cluster |
| **Hash indexes** | Use a B-tree index, which also finds equal values |
| **PostgreSQL's text of `EXPLAIN` plans** | Tenax plans queries in its own way, so it gets [an `EXPLAIN` of its own](docs/plan/milestone-5.6.md). Until then the statement is refused |

## Built to be broken

A database earns trust by surviving bad days, so Tenax is designed around causing them on purpose.

- **Simulated clusters.** Several nodes run in one test with a fake clock, network and disk. Every failure comes with a token that replays it exactly.
- **Real PostgreSQL as the judge.** PostgreSQL 18's own regression tests run unmodified, and random queries are compared against a live server.
- **Generated tests.** Rules such as "encoding never changes sort order" are checked against random input, then shrunk to the smallest failing case.
- **Real chaos.** Live clusters face killed processes, split networks and frozen disks while a checker looks for lost or duplicated writes.
- **Benchmarks under fire.** Speed is measured [while things fail](docs/benchmarks/README.md#5-performance-under-faults), not only on a good day.

## Roadmap

*Make it work, make it right, make it fast*, in that order.

| Phase | What it brings | Status |
|---|---|---|
| **0. Prototype** | `psql` to FoundationDB and back, to test the riskiest assumptions | [Done](docs/decisions/evidence) |
| **1. Core database** | Tables, indexes, joins, transactions and `COPY`; survives failures; runs real applications; a first Helm chart and pre-release | In progress |
| **2. Scale** | Schema changes without downtime, spreading out write hotspots, a FoundationDB client in pure Blood | Planned |
| **3. v1.0** | `PL/pgSQL`, triggers, JSONB, window functions, partitioning, TLS, permissions, backups, Kubernetes for production | Planned |
| **After v1.0** | Long transactions, `LISTEN/NOTIFY`, built-in versions of 19 popular extensions | Designed |

Each phase has concrete [pass or fail gates](docs/plan/phase-gates.md).

## Known limits

Better to hear these now than in production. For v1.0:

- **Transactions are small and should be short.** One can read and write about 9 MB. It may last longer than 5 seconds only while nobody else changes what it has read. Both limits come from FoundationDB. Large `COPY` loads can run in batches with `tenax.copy_chunked`, and index builds will too.
- **Conflicts fail instead of waiting.** When two transactions change the same row, one gets error `40001` and must retry. `NOWAIT` is not supported. `SKIP LOCKED` is an error unless you turn on a setting, and even then it does not really skip: workers asking for a job at the same moment get the same one, and all but one must retry.
- **Text is sorted byte by byte,** as with PostgreSQL's collation `C`, until ICU collations arrive in Phase 3. Until then, `upper`, `lower` and `ILIKE` change only the letters A to Z.
- **Not an analytics engine.** Scans over whole large tables travel across the network.
- **No C extensions.** Popular ones are planned as built-in versions instead.

## Documentation

| Document | What's inside |
|---|---|
| [Plan](docs/plan/README.md) | The goal, the milestones and which are done, and what each one must prove |
| [Architecture](docs/architecture.md) | How a statement travels through Tenax, and which package does what |
| [Server](docs/server.md) | How to start `tenax`, its settings, and how it serves many clients with few threads |
| [Transactions](docs/transactions.md), [storage](docs/storage.md), [catalog](docs/catalog.md), [execution](docs/execution.md) | How the engine is designed |
| [PostgreSQL](docs/postgres-compatibility.md) and [FoundationDB](docs/foundationdb.md) | How Tenax matches the one and lives within the limits of the other |
| [Testing](docs/testing.md) and [testkit](testkit/README.md) | Generated tests, simulated clusters, and how to run PostgreSQL's own test suite |
| [Benchmarks](docs/benchmarks/README.md) | Tenax next to PostgreSQL, run after run, how to repeat it, and what will be measured later |
| [Decisions](docs/decisions/README.md) | The major design decisions: why they were made, what else was possible, and what they cost |
| [Agent instructions](AGENTS.md) | Rules for the AI coding agents that help build Tenax, and a map of every document |

## License

[Apache-2.0](LICENSE). Third-party notices are in [NOTICE](NOTICE).

Tenax is an independent project. It is not affiliated with or endorsed by the PostgreSQL, FoundationDB or Blood projects.
