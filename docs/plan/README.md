# Tenax plan

What gets built, in which order, and what must be true before each step counts as done. *How* it is built is in the topic documents; [AGENTS.md](../../AGENTS.md) says which one to read when. *Why* is in the [decision records](../decisions/README.md).

**Working on a milestone? Read only its file.** Each one lists the tasks and the exit criteria.

**Large milestones have parts,** such as 3.1 to 3.4. Each part is a milestone of its own, with its own file and exit criteria. The file of the large one says in which order the parts come and why. Where another document says "Milestone 3", it means all of its parts: something is due *from* Milestone 3 as soon as the part that builds it is done, and Milestone 3 *ends* with its last part.

- A box is ticked when its criterion is met, together with the change that meets it.
- Nothing else about progress is written down here: no results, dates, commits or test numbers. CI has them.
- Tasks and criteria change only when the owner decides something. There are no time estimates.

## Goal

A stateless SQL server in Blood (`tenax`) that speaks the PostgreSQL wire protocol over FoundationDB 8.0.1+ (API version 800). Applications connect as if to PostgreSQL. FoundationDB replicates the data, replaces failed machines, spreads the data and moves it while in use. Tenax adds SQL, the catalog, planning, execution and PostgreSQL's exact protocol and errors.

**Make it work, make it right, make it fast**, in that order. Speed is measured from Phase 1 on, but targets are set only after Phase 1, from measured data. [docs/benchmarks](../benchmarks/README.md) defines the benchmarks and keeps their results.

Tenax is built to production standards, but stays labelled **"not for production until Blood is"**: Blood is pre-alpha, its ownership checker has known gaps, and its cryptography and TLS are unaudited.

## Milestones

What each phase as a whole must prove is in [phase-gates.md](phase-gates.md). What could go wrong, and what v1.0 will not do well, is in [risks.md](risks.md).

| Milestone | What it builds | State |
|---|---|---|
| **Phase 0: Prototype** | | |
| P | A throwaway slice from `psql` to FoundationDB that answers the riskiest questions | Done ([old text](https://github.com/tenax-db/tenax/blob/3289b66/docs/PLAN.md#phase-0-prototype)) |
| **Phase 1: MVP** | **Passes all of Tier A. Needs nothing of Tier B except what [`test_setup`](../audit/tier-a-dependencies.md#what-test_setup-needs) and real applications need** | |
| 0 | Workspace, regression runner, audit of the tests | Done ([old text](https://github.com/tenax-db/tenax/blob/3289b66/docs/PLAN.md#milestone-0-workspace-oracle-harness--dependency-audit)) |
| [1](milestone-1.md) | Wire protocol, sessions, the server | Done |
| [2](milestone-2.md) | Storage, transactions, catalog, simulation of several servers | Done |
| [**3**](milestone-3.md) | **Core SQL** | |
| [3.1](milestone-3.1.md) | One table: create, write, read, change, delete | Done |
| [3.2](milestone-3.2.md) | Transactions through SQL | Done |
| [3.3](milestone-3.3.md) | All types and functions of Phase 1, and the measurements | Done |
| [3.4](milestone-3.4.md) | `COPY`, temporary tables, `ALTER TABLE`, `test_setup` | Done |
| [**4**](milestone-4.md) | **Proof under failures** | |
| [4.1](milestone-4.1.md) | One address for clients: the image, HAProxy, stopping and adding servers | Done |
| [4.2](milestone-4.2.md) | Network splits, killed and frozen processes | Done |
| [4.3](milestone-4.3.md) | Moving data, large data, the first benchmarks | Done |
| [**5**](milestone-5.md) | **A relational database** | |
| [5.1](milestone-5.1.md) | Indexes, `UNIQUE`, `ON CONFLICT` | Done |
| [5.2](milestone-5.2.md) | Joins, grouping, subqueries, `WITH` | Done |
| [5.3](milestone-5.3.md) | `CHECK` and foreign keys, also deferred ones | Done |
| [5.4](milestone-5.4.md) | Sequences, views, prepared statements | Done |
| [5.5](milestone-5.5.md) | What applications need: some of arrays, stored JSON, driver metadata, advisory locks | Done |
| [5.6](milestone-5.6.md) | Recorded applications and the main benchmarks | |
| [5.7](milestone-5.7.md) | The whole code reviewed: bugs, needless code, slow tests, speed, security | |
| [6](milestone-6.md) | All of Tier A | |
| [**7**](milestone-7.md) | **Real applications and the first published numbers** | |
| [7.1](milestone-7.1.md) | Django, SQLAlchemy, Gitea, Keycloak | |
| [7.2](milestone-7.2.md) | Temporal, Redmine, Nextcloud, and how long transactions last | |
| [7.3](milestone-7.3.md) | Phase 1 benchmarks | |
| [7.4](milestone-7.4.md) | Deployment: Helm chart, Docker Compose, guides | |
| **Phase 2: Scale** | **Removes what limits Phase 1 in large deployments** | |
| [8](milestone-8.md) | Online schema changes | |
| [9](milestone-9.md) | Writes that scale with the number of machines | |
| [**10**](milestone-10.md) | **Below the storage interface.** Runs beside other milestones | |
| [10.1](milestone-10.1.md) | Tenax inside FoundationDB's simulator | |
| [10.2](milestone-10.2.md) | A FoundationDB client in Blood | |
| **Phase 3: v1.0** | **Completes Tier B and makes Tenax ready for production** | |
| [**11**](milestone-11.md) | **Types, search and collations** | |
| [11.1](milestone-11.1.md) | All of arrays, ranges, types made by users | |
| [11.2](milestone-11.2.md) | All of JSON | |
| [11.3](milestone-11.3.md) | Full-text search and GIN indexes | |
| [11.4](milestone-11.4.md) | ICU collations | |
| [**12**](milestone-12.md) | **Programs in the database, analytics and partitions** | |
| [12.1](milestone-12.1.md) | SQL functions, `PL/pgSQL`, cursors | |
| [12.2](milestone-12.2.md) | Triggers, views that can be changed, `MERGE` | |
| [12.3](milestone-12.3.md) | Window functions and grouping sets | |
| [12.4](milestone-12.4.md) | Inheritance and partitioning | |
| [**13**](milestone-13.md) | **All of Tier B** | |
| [13.1](milestone-13.1.md) | Roles, privileges, row-level security | |
| [13.2](milestone-13.2.md) | The features of Tier B that no other milestone builds | |
| [13.3](milestone-13.3.md) | Statistics and planning by cost | |
| [13.4](milestone-13.4.md) | The climb to all of Tier B | |
| [**14**](milestone-14.md) | **Ready for production** | |
| [14.1](milestone-14.1.md) | TLS and the client's address | |
| [14.2](milestone-14.2.md) | Metrics, tracing, and Kubernetes for production | |
| [14.3](milestone-14.3.md) | Backup, restore, upgrades | |
| [14.4](milestone-14.4.md) | Certification of v1.0 | |

## When the owner approves

Work stops for approval at the end of Milestones 4, 5 and 7, and from Milestone 8 on at the end of each whole milestone. Everything before a gate must be done by then: Milestones 2 and 3 belong to the first one. Work of a later round may already be going on beside the last part, as the tables below allow.

Between the gates the owner sees each part when it is done, but nothing waits. What only the owner decides stays so, such as a new decision record, a dependency, a tier, a ledger entry and anything that costs money.

## What can run at the same time

A part starts as soon as what it needs is on `main`, not when the part with the number before it is done. The work inside "already before" touches no package that others change, so it fills a free lane.

| Part | Needs | Already before |
|---|---|---|
| 3.1 | 2 | |
| 3.2 | 3.1 | In `testkit`: the stricter isolation rule, and the replay on PostgreSQL |
| 3.3 | 3.1 for the binder | After 2: types, functions and time zones as libraries, and the measurements |
| 3.4 | 3.1. `test_setup` needs 3.3, chunked `COPY` needs 3.2 | The text formats of `COPY`, the helper functions |
| 4.1 | 2 | |
| 4.2 | 3.2, 4.1 | The harness that splits networks and kills processes |
| 4.3 | 3.2, 4.1 | The benchmark runner |
| 5.1 | 3.3, 4 | |
| 5.2 | 3.3, 4. The join through an index needs 5.1 | |
| 5.3 | 5.1. Its generated tests need 5.2 | What the proof still leaves out |
| 5.4 | 3.2. One criterion needs `ALTER TABLE` of 3.4 | The model of sequences |
| 5.5 | 5.2 and 5.4 for `\d` and the driver metadata | After 3.3: arrays and JSON as libraries. After 3.2: advisory locks |
| 5.6 | 5.1 to 5.5 | Recording the applications on PostgreSQL |
| 5.7 | 5.6 | |
| 6 | 5.6 | The tool that breaks the code on purpose |
| 7.1, 7.2 | 5.6 | The tests of the applications, run on PostgreSQL |
| 7.3 | 6, 7.1, 7.2 | |
| 7.4 | 4.1, 4.2 | Its design, after 4.1 |
| 8 | 5.6 | The proof of its states |
| 9 | 5.6. Hash buckets need 8 | |
| 10.1 | 2 | |
| 10.2 | 2. Its last criterion needs 4.2 | |
| 11.1 | 5.6 | |
| 11.2 | 5.6. Functions that return arrays need 11.1 | The language of `jsonpath` |
| 11.3 | 5.6. GIN needs 8, 11.1 and 11.2 | Full-text search as a library |
| 11.4 | 5.6, and the owner's choice | |
| 12.1 | 5.6 | The parser of `PL/pgSQL` |
| 12.2 | 5.6. Triggers need 12.1 | |
| 12.3 | 5.6 | |
| 12.4 | 5.6. Partitions need 8 and 12.2 | |
| 13.1 | 5.6 | |
| 13.2 | 5.6. Objects made by users need 12.1 | Its types as libraries |
| 13.3 | 5.6. The cost of hash buckets needs 9 | |
| 13.4 | 11, 12, 13.1 to 13.3 | |
| 14.1 | 4.1. Its tests of rights need 13.1 | |
| 14.2 | 7.4. TLS and backups in the chart need 14.1 and 14.3 | Metrics and tracing |
| 14.3 | 5.6 | |
| 14.4 | everything | |

**Phase 1 in three lanes.** The first lane is the longest chain: whatever delays it delays everything, so it always gets a free worker first.

| Round | Lane 1 | Lane 2 | Lane 3 |
|---|---|---|---|
| 1 | 3.1 | 3.3, libraries and measurements | 4.1 |
| 2 | 3.2 | 3.3, the binder | 3.4 |
| 3 | 4.2 | 4.3 | 5.4 |
| 4 | 5.1 | 5.2 | 5.5, arrays, JSON and advisory locks |
| 5 | 5.3 | 5.5, the rest | 10.1 |
| 6 | 5.6, then 5.7 | 10.1 | 7.4 |
| 7 | 7.1 | 7.2 | 6 |
| 8 | 7.3 | | |

A round is not a gate: a lane that is done goes on. Milestone 4 stays before indexes and joins, as [chosen](../choices.md#real-clusters-early). 7.3 runs alone, because other work would spoil its numbers. How lanes stay out of each other's way is in [workflow.md](../workflow.md#working-agreement).

## What is not built

* **Never (Tier C, PostgreSQL's physical storage):** heap tuple identifiers (`ctid`), page counts of `VACUUM` and visibility maps, tablespaces, replica identity, two-phase commit (`PREPARE TRANSACTION`), lock-wait isolation tests, and matching the text of PostgreSQL's `EXPLAIN` plans.
* **Out of scope:** rewriting `fdbserver` itself (consensus, logs, data distributor, storage engine) in Blood. Tenax builds on real FoundationDB clusters.
* **After v1.0, transactions** ([long-transactions.md](../future/long-transactions.md)): interactive transactions over 5 seconds whose data others change meanwhile, transactions over 10 MB, and `READ COMMITTED`, `SELECT ... FOR UPDATE`, `NOWAIT` and `SKIP LOCKED` that wait for locks.
* **After v1.0, other:** the index families `GiST`, `SP-GiST` and `BRIN`; `LISTEN/NOTIFY` (FoundationDB's watches or its change feed) and logical replication (the change feed, still experimental in FoundationDB 8.0); built-in versions of 19 popular extensions ([extensions.md](../future/extensions.md)). A twentieth, `btree_gin`, comes in [11.3](milestone-11.3.md).
* **An experiment, in no milestone:** running the C code of an extension, compiled to [WebAssembly](../future/extensions.md#an-experiment-extensions-compiled-to-webassembly).
* **Not planned:** loading C extension modules, and very large extensions such as PostGIS, TimescaleDB and Citus.
