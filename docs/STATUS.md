# Status

Where the project stands. Update this after every merge.

**Milestone 0 is built and waits for the owner.** There is no engine yet; Milestone 1 starts it.

## Regression tests

There is no Tenax server to test, so these are the numbers of the measuring tool itself, against vanilla PostgreSQL 18.6.
Anything below 100% would be a fault of the tool.

| Tier (proposed) | Files | Statements |
|---|---|---|
| A | 27 of 27 | 2362 of 2362 |
| B | 163 of 163 | 43717 of 43717 |
| C | 43 of 43 | 6118 of 6118 |
| **All** | **233 of 233** | **52197 of 52197** |

- The numbers are the same in strict and order-aware mode, one at a time and in parallel.
- Ledger: 0 entries.
- Flaky tests: none seen in 8 parallel and 6 serial runs, each on a server that was not left behind by a crash.
- `testkit self-test`, which runs 12 small tests, most of them wrong on purpose, with and without a server: 0 surprises.

Every run in CI attaches its scoreboard.

## Milestone 0

| Exit criterion | State |
|---|---|
| The runner reports 100% against PostgreSQL 18 | Done |
| CI fails if a vendored test file is modified | The check works on the development machine for changed, added and deleted files. CI has not run yet |
| Tiers and dependency audit approved by the owner | Waiting for the owner |
| The scoreboard is published on every commit | Needs the first push |

## Waiting for the owner

- [Tiers and the gate of Phase 1](audit/tier-a-dependencies.md#decisions-for-the-owner)
- [Arrays, `SKIP LOCKED` and the first start of Keycloak](audit/application-sql.md)
- [Findings 0001 to 0004](decisions/), all still "proposed"

## Regression seeds

No `bt1_` tokens yet.
