# Status

Where the project stands. Update this after every merge.

**Milestone 0 is done, and Milestone 1 has begun.** On 25 December 2026 the owner approved Milestones 1 and 2 together. Work stops before
Milestone 3. There is no engine yet.

## Regression tests

There is no Tenax server to run them against, so these are the numbers of the measuring tool itself, against vanilla PostgreSQL 18.6.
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
| CockroachDB's, recorded anew, and our own | 63 of 63 (39 and 24) | 3783 of 3783 |

Tenax itself, [in memory and without a socket](../testkit/README.md#scripts-against-tenax), passes 19 of the 63 scripts and 930 of the 3783 steps. The other
44 need something that does not exist yet, mostly tables. `testkit/tenax_wire.toml` gives the reason for each.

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
| Parser (`tenax-parser`) | Done for transactions, settings and `SELECT` without `FROM`. Everything else gets `0A000` |
| One client's connection, and answers to statements that need no storage (`tenax-server`) | Done without a socket. There is no program to start yet |

What the model covers:

| Model | States | Steps | Pairs of model and real code |
|---|---|---|---|
| The session, in five parts | 189 | 3,262 | 514 pairs, 8,530 steps |
| Cancel requests, with 2 servers and 3 sessions | 3,379 | 47,847 | The same states, with the real key table and sessions |

- PostgreSQL 18.6 gives the predicted answer to 3,261 of the 3,262 steps. The other one is a commit that [PostgreSQL loses](postgres-compatibility.md#the-session).
- Each part of the session model holds at most two statement names and two portal names. More names are covered only by random conversations of up to 300 steps.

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

No `bt1_` tokens yet.
