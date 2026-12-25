# Status

Where the project stands. Update this after every merge.

**Milestone 0 is done. Milestone 1 is done except for one exit criterion, which needs tables.** On 25 December 2026 the owner approved Milestones 1
and 2 together. Work stops before Milestone 3. The program `tenax` serves many clients, but only with statements that need no storage.

## Regression tests

Tenax has no tables yet, so these are the numbers of the measuring tool itself, against vanilla PostgreSQL 18.6.
Anything below 100% would be a fault of the tool.

| Tier | Files | Statements |
|---|---|---|
| A | 26 of 26 | 2350 of 2350 |
| B | 163 of 163 | 43717 of 43717 |
| C | 44 of 44 | 6130 of 6130 |
| **All** | **233 of 233** | **52197 of 52197** |

- The numbers are the same in strict and order-aware mode, one at a time and in parallel.
- Ledger: 0 entries.
- Flaky tests: none seen in 9 parallel and 7 serial runs, each on a server that was not left behind by a crash.

The [isolation tests](testing.md#isolation-tests) have scoreboards of their own, also against PostgreSQL 18.6:

| Suite | Files | Permutations | Runs without a failure |
|---|---|---|---|
| PostgreSQL's isolation tests | 124 of 124 | 3081 of 3081 | 10, of which 3 with one CPU |
| Hermitage | 14 of 14 | 42 of 42 | 10, of which 3 with one CPU |

- PostgreSQL's own runner passes the same 124.
- Serial orders in Hermitage: at Read Committed 12 of 14 scenarios show an anomaly, at Repeatable Read 4, at Serializable none.
- PostgreSQL 18.6 does what Hermitage says in every scenario.

The [wire scripts](../testkit/README.md#wire-scripts) have one too, also against PostgreSQL 18.6:

| Scripts | Files | Steps |
|---|---|---|
| CockroachDB's, recorded anew, and our own | 68 of 68 (39 and 29) | 4051 of 4051 |

Tenax itself passes 28 of the 68 scripts and 3160 of the 4051 steps, the same [in memory and over a socket](../testkit/README.md#scripts-against-tenax). The other
40 need something that does not exist yet, mostly tables. `testkit/tenax_wire.toml` gives the reason and the milestone for each.

`testkit self-test` runs 12 small regression tests, 10 small isolation tests and 13 small wire scripts, most of them wrong on purpose, with and
without a server: 0 surprises.

Every run in CI attaches its scoreboard.

## Milestone 0

| Exit criterion | State |
|---|---|
| The runner reports 100% against PostgreSQL 18 | Done |
| CI fails if a vendored test file is modified | Done. CI refused a branch with one changed file and named it |
| Tiers and dependency audit approved by the owner | Done |
| The scoreboard is published on every commit | Done |

## Milestone 1

| Part | State |
|---|---|
| Reading and writing the protocol's messages (`tenax-wire`) | Done |
| Runner for wire scripts, and CockroachDB's scripts | Done. Four scripts are left out, because they test only what CockroachDB or PostGIS has |
| The session, the buffer that holds an answer back, and cancel keys (`tenax-wire`) | Done as plain functions |
| The model of the session, and PostgreSQL's verdict on it | Done |
| Login with `trust` and SCRAM-SHA-256 (`tenax-wire`) | Done as a plain function |
| PostgreSQL's 405 settings (`tenax-settings`) | Done, without savepoints. Settings that mean nothing to Tenax are checked and kept |
| Parser (`tenax-parser`) | Done for transactions, settings, `SELECT` without `FROM` and plain `VALUES`. Everything else gets `0A000` |
| One client's connection, and answers to statements that need no storage (`tenax-server`) | Done |
| The program `tenax` around it: sockets, queue, limits, cancel, shutdown, health check and log ([server.md](server.md)) | Done, without TLS. A cancel request for another server is dropped until Milestone 2 |
| Its [simulation](testing.md#the-simulated-server) | Done: 37 goals, all reached in the 400 runs of each `blood test`. With 35 of them, more than 300,000 other runs had no problem, but many of these repeated each other, because neighbouring seeds overlapped before Blood 0.0.23 |
| Load test | Done, numbers [below](#load-test) |
| [Real drivers](../testkit/README.md#real-drivers) | Done: `psql`, `libpq`, `psycopg`, JDBC and `tokio-postgres` print the same with Tenax as with PostgreSQL 18.6, in 22 sections each |
| arm64 | A workflow that is started by hand. It passed for `a91b0af` on 25 December 2026 |

| Exit criterion | State |
|---|---|
| Five drivers connect and execute simple and extended queries | Done |
| JDBC reports the isolation level | Done: `READ COMMITTED` on a new connection, and each of the four levels after it was set |
| 5,000 idle connections | Done |
| Far more statements than the server can run | Done |
| 1,000 clients that never read | Done |
| The session machine and cancel requests are proved | Done |
| Every step of the session model, with PostgreSQL, the model and Tenax | **Open until Milestone 5.** Tenax passes 2,960 of the 3,262 steps. Another 301 need a deferred foreign key, and one is a commit that PostgreSQL loses |
| Broken and hostile messages, and 5,000 unfinished logins | Done |
| Framing and fragmentation tests with replay tokens | Done |
| Wire scripts that need only constant queries | Done. None of them is in `testkit/tenax_wire.toml`, which also names the scripts that come close |

What the model covers:

| Model | States | Steps | Pairs of model and real code |
|---|---|---|---|
| The session, in five parts | 189 | 3,262 | 514 pairs, 8,530 steps |
| Cancel requests, with 2 servers and 3 sessions | 3,379 | 47,847 | The same states, with the real key table and sessions |

- PostgreSQL 18.6 gives the predicted answer to 3,261 of the 3,262 steps. The other one is a commit that [PostgreSQL loses](postgres-compatibility.md#the-session).
- Each part of the session model holds at most two statement names and two portal names. More names are covered only by random conversations of up to 300 steps.

### Load test

The [large load test](../testkit/README.md#load-test) of 25 December 2026, with client and server on one machine with 32 CPUs. The server had 71 threads in every scenario.

| Scenario | Result |
|---|---|
| 5,000 idle connections | 11.9 kB of memory for each. A new client logs in and gets its answer in 0.7 ms, at worst 1.3 ms |
| 5,000 unfinished logins | 20 clients: 20,029 statements per second before, 19,620 with them. A cancel request took 0.8 ms |
| 420 clients for 8 running statements | 377 finished statements per second before, 383 in the storm, 375 after it. 148,795 refused with `53000`, in 0.1 ms, at worst 9.0 ms. None of 378 `COMMIT`s refused, the slowest took 4.0 ms |
| 1,000 clients that never read 20 MB each | 20 other clients: 18,970 statements per second before, 9,723 while the answers are made (between 3,333 and 11,392 in other runs), 19,883 while nobody reads them. All 1,000 closed after 12.4 s, with a write timeout of 10 s. At most 3.2 GB of memory |
| Nested statements of 64 MiB | An error for each, no crash. At most 6.8 GB of memory and 10.3 s |
| 25 messages of 64 MiB, one after the other | Another client waits at most 31.6 ms for its `SELECT 1`, with half of them at 0.3 ms. At most 405 MB of memory |

The nested statements show a gap: the memory of the parser [has no limit yet](server.md#limits).

## Milestone 2: BloodArch

[BloodArch](../bloodarch/README.md) checks on every push the list of allowed uses between packages, that each `package.blood` matches the uses of its
package, that packages do not use each other in a circle, and that FFI is declared only in the packages of
[ADR-0042](decisions/0042-three-ffi-packages.md). It also checks that the network services (`std.sys.Net`, `std.sys.Host`, `std.sys.Unix`,
`std.sys.bind_udp`, `std.sys.dial_udp`) are used only in `tenax-server` and `tenax-testkit`, that `std.perf` and `storage.Transaction.open` are used
only in `tenax-fdb-ffi`, that the simulated store (`tenax-storage/sim_*`) is used only in `tenax-testkit` and the tests, and that shipped code uses no
`std.dbg`. On 25 December 2026 every rule was shown with a deliberately bad change, among them a use that is not allowed (`tenax-types` of
`tenax-wire`, `tenax-server` of `tenax-testkit`, and `bloodarch` of `tenax-types`), a circle, and a package that declares FFI but may not.

## Milestone 2: values, keys, rows and layouts

Plain functions from values to bytes and back ([storage.md](storage.md#the-bytes)). `tenax-txn` writes large rows in pieces to
[the store](#milestone-2-the-store) (`txn/rows.blood`). Indexes and tables are not written yet.

| Part | State |
|---|---|
| Values of all Phase 1 types, and PostgreSQL's comparison (`tenax-types`) | Done. Text form, casts and functions come in Milestone 3, `json` and `jsonb` in Milestone 5 |
| Key codec, and which types are faithful | Done |
| Row codec, and large rows in pieces | Done |
| Layouts, and all keys and ranges built from them | Done for the one layout of Phase 1. A test runs a second, invented layout |
| Versions and example bytes | Done for rows, index entries, layouts, the cluster and markers. Sequences and schema jobs get theirs with their code |

[`testkit order`](../testkit/README.md#sort-order) lets PostgreSQL 18.6 sort drawn values of 20 types in all four forms, and compares the result with
`Value.compare` and with the key bytes. On 25 December 2026 there was no difference in 1,600,000 values and 60,246 rows of 2 to 4 columns. Every run in
CI compares 160,000 values and about 60,000 rows.

## Milestone 2: the store

The capability [`KvStore`](foundationdb.md#the-capability-kvstore), with FoundationDB and [in memory](testing.md#the-simulated-store). The program `tenax` does not use it yet.

| Part | State |
|---|---|
| `KvStore` (`tenax-storage`) | Done |
| FoundationDB 8.0.1 behind it (`tenax-fdb-ffi`) | Done. On arm64 it is built and its tests pass, but it was not compared with a cluster there |
| Error codes | Done: all 325 of FoundationDB and 3 of our own. After 30 of these 328 the commit did not happen, after any other code that is unknown |
| `SimKvStore` with its faults | Done. A list says [what is simpler](testing.md#the-simulated-store) than in FoundationDB |
| Planted bug that needs one order of two commits | Done. It shrinks to two transactions, and its token repeats it |

[`testkit store`](../testkit/README.md#the-simulated-store-against-foundationdb) runs the same scripts on both. On 25 December 2026, with three `fdbserver` processes of version 8.0.1:

| Part | Runs | Differences |
|---|---|---|
| Random scripts, seeds 1, 2, 3 and 4711, the last one on a new cluster | 27,929, with 155,807 transactions and 118,468 reads | 0 |
| Table of operations, inputs and states | 1,526, of which 696 break two rules or more | 0 |
| Sizes around the largest transaction | 6 | 0 |
| Orders of two transactions | All 131,943, with 8,275 conflicts | 0 |
| Concurrent transactions, only on FoundationDB | 200 rounds, with 2,179 commits that shared a version | The judge found nothing wrong |
| Checks of the C client, with 408 open transactions | 1 | No problem found |

- Every run in CI does a small version: 200 scripts, the table, 543 orders and 10 rounds. The [nightly run](workflow.md#the-nightly-run) does all of it with a new seed.
- **Two open differences,** found by the first nightly run with a new seed (51757449102) in 4,642 random scripts. Both repeat every time with `testkit store --replay`, and the nightly run fails until they are settled:
  - A transaction starts a snapshot read of a range that holds a key waiting for its versionstamp, and stops the read. FoundationDB then refuses the commit with 1036, and the simulated store commits: `bt1_5_store_14863961316883043225_8_0_0_0_0_0_0_0_7_0_0_0_0_0_0_0_0_0_0_0_0_0_0_1_0_0_12_2_0_0_0_0_0_0_0_0_1_3_0_0_2_0_0_3_0_0_0_0_0_0_0_0_0_0_0_0_1_26_0_0_0_0_0`
  - A transaction that is eight seconds old reads the metadata version. FoundationDB still answers, and the simulated store says 1007: `bt1_5_store_14863961316883047234_14_0_9_1_0_0_1_1_5_1_3_0_0_15_2_4_1_3_5_2_11_1_0_16_1_2_0_5_0_1_25_1_1_2_0_8_3_4_0_1_7_1_0_1_2_1_0_2_0_0_0_0_0_0_0_0_0_0_0_0`
- Watches, cancelled scopes, batch priority and commits with an unknown outcome are not part of the comparison.

## Milestone 2: transactions

One SQL transaction as FoundationDB transactions over [`KvStore`](foundationdb.md#the-capability-kvstore). The calls are in
[Using `tenax-txn`](transactions.md#using-tenax-txn). The program `tenax` does not use the package yet.

| Part | State |
|---|---|
| Write buffer with command numbers and savepoints | Done |
| Recorded reads | Done |
| One byte limit of 9,000,000 for the whole transaction (`54000`) | Done, also for a transaction that only reads |
| Large rows | Done |
| Foreign key conflict ranges | Done as plain functions |
| Commit markers, the sweeper and the resolver | Done. Nobody calls the sweeper regularly yet; that comes with several servers |
| Renewing snapshots by one task for the whole server | Done |

The tests are in [The tests of transactions](testing.md#the-tests-of-transactions). On 25 December 2026:

| Test | Numbers | Result |
|---|---|---|
| [Orders of two transactions](../testkit/README.md#orders-of-two-transactions) | 1,381 pairs, 183,473 orders | 0 differences between FoundationDB and the simulated store, with three `fdbserver` processes of version 8.0.1, and every result fits the order of the commits |
| Stateful comparison | 1,000 histories in each of 3 tests, in every `blood test` | Every goal reached at least 205 times in 1,000, with each of 10 seeds |
| Simulation of 2 or 3 servers | 100 seeds, 3 trials in each of 5 tests | No problem |
| [Proofs](../testkit/README.md#proofs) | See below | Every model proved, and every planted mistake found |

| Model | Runs | Largest run | Mistakes found |
|---|---|---|---|
| Renewing the snapshot | 8 | 10,653,532 states, 62,054,711 steps | 15 of 15 |
| Marker, fence and sweeper | 1 | 1,654 states, 12,316 steps | 9 of 9 |
| Foreign keys | 17 | 1,126,204 states, 5,801,168 steps | 11 of 11 (9 leave out something, 2 declare too much) |

- CI runs 517 of the orders on FoundationDB on every push, and `blood test` runs all of them on the simulated store.
- The [nightly run](workflow.md#the-nightly-run) does all orders on FoundationDB and the proofs, and draws 100 new seeds of
  the simulation. The proofs take about 9 minutes with 4 CPUs in a dev build.
- What the foreign key model leaves out: deferred checks, savepoints other than those of a failed statement, `SET DEFAULT`,
  a table that references itself, a child whose key is `NULL` at the start, several foreign keys at once, and commits with an
  unknown end.

What the exit criteria still lack:

- **Stateful transaction/savepoint model:** everything holds except DDL that is undone by `ROLLBACK TO SAVEPOINT`. That
  needs the catalog.
- **Multi-node simulation:** marker recovery against the sweeper passes in the simulation of `tenax-txn` with 2 or 3
  simulated servers. Missing: whole servers with sessions and network, and schema changes.
- **A simulation campaign fails when a goal is never reached:** the simulation of `tenax-txn` checks its own goals, that
  every surviving session commits after the faults, and that `08007` has a cause, shown with invented wrong stories.
  Missing: the campaign of whole servers.
- **A server that refuses an unknown stored format:** raising the format version aborts a transaction that writes or locks
  a row for update (a test of `tenax-txn` shows it). Missing: the server that refuses to start or read.

## Waiting for the owner

- [Decision records](decisions/README.md) with status `proposed`: none

Ideas to put to the owner when their milestone begins. None of them is decided:

| Milestone | Idea |
|---|---|
| 3 | Merge recorded ranges when a transaction has too many, instead of failing with `54000` |
| 3 | How advisory locks work, and what `LOCK TABLE` and `lock_timeout` do ([ADR-0074](decisions/0074-advisory-locks-lock.md)) |
| 5 | Measure how many conflicts changed nothing that the statement used, to see whether such transactions are worth saving |
| 5 | Choose between joins with FoundationDB's estimate of a range's size |
| 5 | Turn outer joins into inner joins only with a small table of proven rules |
| 7 | Measure the fixed number of running statements under many conflicts ([ADR-0053](decisions/0053-bounded-statement-queue.md)) |
| 8 | A foreign key that is still being added checks, but does not cascade |
| 11 | Bring the extension `uuid-ossp` forward, for Fineract |
| 12 | Let `CREATE EXTENSION pgcrypto` succeed, for Umami, and refuse only the functions that are missing |
| 12 | Make `CREATE DATABASE ... TEMPLATE` fast: the tests of Synapse create 4,034 copies |

## Regression seeds

| Token | Where | What it repeats |
|---|---|---|
| `bt1_7_planted_356_1_0_0_0_0_0_1_1` | `storage/sim_planted_tests.blood` | A bug built in on purpose that needs one certain order of two commits. Shrinking leaves two transactions |
