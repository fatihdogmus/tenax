# Tenax plan

What gets built, in which order, and what must be true before each step counts as done. *How* it is built is in the topic documents; [AGENTS.md](../../AGENTS.md) says which one to read when. *Why* is in the [decision records](../decisions/README.md).

**Working on a milestone? Read only its file.** Each one lists the tasks and the exit criteria.

- A box is ticked when its criterion is met, together with the change that meets it.
- Nothing else about progress is written down here: no results, dates, commits or test numbers. CI has them.
- Tasks and criteria change only when the owner decides something. There are no time estimates.

## Goal

A stateless SQL server in Blood (`tenax`) that speaks the PostgreSQL wire protocol over FoundationDB 8.0.1+ (API version 800). Applications connect as if to PostgreSQL. FoundationDB replicates the data, replaces failed machines, spreads the data and moves it while in use. Tenax adds SQL, the catalog, planning, execution and PostgreSQL's exact protocol and errors.

**Make it work, make it right, make it fast**, in that order. Speed is measured from Phase 1 on, but targets are set only after Phase 1, from measured data. [BENCHMARKS.md](../BENCHMARKS.md) defines the benchmarks.

Tenax is built to production standards, but stays labelled **"not for production until Blood is"**: Blood is pre-alpha, its ownership checker has known gaps, and its cryptography and TLS are unaudited.

## Milestones

What each phase as a whole must prove is in [phase-gates.md](phase-gates.md). What could go wrong, and what v1.0 will not do well, is in [risks.md](risks.md).

| Milestone | What it builds | State |
|---|---|---|
| **Phase 0: Prototype** | | |
| P | A throwaway slice from `psql` to FoundationDB that answers the riskiest questions | Done ([old text](https://github.com/fatihdogmus/tenax/blob/3289b66/docs/PLAN.md#phase-0-prototype)) |
| **Phase 1: MVP** | **Passes all of Tier A. Needs nothing of Tier B except what [`test_setup`](../audit/tier-a-dependencies.md#what-test_setup-needs) and real applications need** | |
| 0 | Workspace, regression runner, audit of the tests | Done ([old text](https://github.com/fatihdogmus/tenax/blob/3289b66/docs/PLAN.md#milestone-0-workspace-oracle-harness--dependency-audit)) |
| [1](milestone-1.md) | Wire protocol, sessions, the server | Done, except one criterion that needs Milestone 5 |
| [2](milestone-2.md) | Storage, transactions, catalog, simulation of several servers | In progress |
| [3](milestone-3.md) | Core SQL, transactions through SQL, `COPY` | |
| [4](milestone-4.md) | Proof under network splits, failures and moving data | |
| [5](milestone-5.md) | Indexes, constraints, joins, sequences, what applications need | |
| [6](milestone-6.md) | All of Tier A | |
| [7](milestone-7.md) | Real applications and the first benchmarks | |
| **Phase 2: Scale** | **Removes what limits Phase 1 in large deployments** | |
| [8](milestone-8.md) | Online schema changes | |
| [9](milestone-9.md) | Writes that scale with the number of machines | |
| [10](milestone-10.md) | A FoundationDB client in Blood, and Tenax inside FoundationDB's simulator. Runs beside other milestones | |
| **Phase 3: v1.0** | **Completes Tier B and makes Tenax ready for production** | |
| [11](milestone-11.md) | Arrays, JSON, GIN indexes, ICU collations | |
| [12](milestone-12.md) | `PL/pgSQL`, triggers, window functions, partitioning | |
| [13](milestone-13.md) | Planning by cost, and all of Tier B | |
| [14](milestone-14.md) | Security, operations, certification of v1.0 | |

## What is not built

* **Never (Tier C, PostgreSQL's physical storage):** heap tuple identifiers (`ctid`), page counts of `VACUUM` and visibility maps, tablespaces, replica identity, two-phase commit (`PREPARE TRANSACTION`), lock-wait isolation tests, and matching the text of PostgreSQL's `EXPLAIN` plans.
* **Out of scope:** rewriting `fdbserver` itself (consensus, logs, data distributor, storage engine) in Blood. Tenax builds on real FoundationDB clusters.
* **After v1.0, transactions** ([long-transactions.md](../future/long-transactions.md)): interactive transactions over 5 seconds whose data others change meanwhile, transactions over 10 MB, and `READ COMMITTED`, `SELECT ... FOR UPDATE`, `NOWAIT` and `SKIP LOCKED` that wait for locks.
* **After v1.0, other:** the index families `GiST`, `SP-GiST` and `BRIN`; `LISTEN/NOTIFY` (FoundationDB's watches or its change feed) and logical replication (the change feed, still experimental in FoundationDB 8.0); built-in versions of 20 popular extensions ([extensions.md](../future/extensions.md)).
* **Not planned:** loading C extension modules, and very large extensions such as PostGIS, TimescaleDB and Citus.
