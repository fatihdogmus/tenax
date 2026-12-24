# Status

Where the project stands. Update this after every merge.

**Milestone 0 is done.** There is no engine yet. Milestone 1 starts it, once the owner says so.

## Regression tests

There is no Tenax server to test, so these are the numbers of the measuring tool itself, against vanilla PostgreSQL 18.6.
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

`testkit self-test` runs 12 small regression and 10 small isolation tests, most of them wrong on purpose, with and without a server: 0 surprises.

Every run in CI attaches its scoreboard.

## Milestone 0

| Exit criterion | State |
|---|---|
| The runner reports 100% against PostgreSQL 18 | Done |
| CI fails if a vendored test file is modified | Done. CI refused a branch with one changed file and named it |
| Tiers and dependency audit approved by the owner | Done |
| The scoreboard is published on every commit | Done |

## Waiting for the owner

- [Which isolation specs Tenax must pass, and how they are judged](audit/isolation-specs.md#decisions-for-the-owner)
- [Decision records](decisions/README.md) with status `proposed`: none

## Regression seeds

No `bt1_` tokens yet.
