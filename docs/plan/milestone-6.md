# Milestone 6: Tier A Regression Climb (Phase 1 Compatibility Gate)

[Back to the plan](README.md)

Parallelizable agent loop (one failing Tier A file per agent, leveraging Blood's sub-second incremental verification):

1. Pick the highest-leverage failing Tier A file from the scoreboard.
2. Minimize the first failing statement and confirm exact PostgreSQL 18 oracle output.
3. Classify: missing feature, engine bug, or legitimate Tier C/ledger candidate.
4. Fix the general behavior, add a shrinking PBT or `bt1_` regression test, and rerun Tier A.

At the start, the owner sets the share of the [core statements](../testing.md#the-core-statements) that must pass. The loop then covers those too.

## Exit criteria

* [ ] 100% of Tier A passes in order-aware mode serially and under PostgreSQL's `parallel_schedule` concurrency, with the ledger empty or owner-approved.
* [ ] The owner's share of the core statements passes in order-aware mode, and CI fails if it ever falls.
* [ ] Small deliberate changes to the engine have been tried in every package. Each one that no test noticed has led to a new test, or to a written reason why it does not matter.
* [ ] Strict-mode Tier A rate and full-suite (Tier A + B + C) pass rates publish on every commit.
