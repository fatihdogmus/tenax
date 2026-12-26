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
  <a href="#built-to-be-broken">Testing</a> ·
  <a href="#roadmap">Roadmap</a> ·
  <a href="#known-limits">Known limits</a> ·
  <a href="docs/plan/README.md">Full plan</a>
</p>

---

**Tenax** is a distributed SQL database in the making. Your application talks to it as if it were PostgreSQL. Underneath, [FoundationDB](https://www.foundationdb.org/) keeps the data replicated, spread out and consistent.

The name is Latin for *holding fast*.

> [!WARNING]
> **There is nothing to install yet.** So far there are a throwaway prototype, the [tool that measures Tenax](testkit/README.md) against PostgreSQL, and a [server](docs/server.md) that logs clients in and answers statements without tables, such as `SELECT 1`. This page describes what it is being built to do, and the [plan](docs/plan/README.md) says which milestones are done. Even after v1.0 it stays "not for production" until [Blood](https://github.com/anomalyco/blood), the pre-alpha language it is written in, is ready for production too.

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
| **After v1.0** | Long transactions, `LISTEN/NOTIFY`, built-in versions of 20 popular extensions | Designed |

Each phase has concrete [pass or fail gates](docs/plan/phase-gates.md).

## Known limits

Better to hear these now than in production. For v1.0:

- **Transactions are short and small:** about 5 seconds and 10 MB of writes, both inherited from FoundationDB. Large `COPY` loads and index builds will run in batches.
- **Conflicts fail instead of waiting.** When two transactions change the same row, one gets error `40001` and must retry. `NOWAIT` is not supported. `SKIP LOCKED` is an error unless you turn on a setting, and even then it does not really skip: workers asking for a job at the same moment get the same one, and all but one must retry.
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
