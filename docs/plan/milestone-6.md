# Milestone 6: Tier A Regression Climb (Phase 1 Compatibility Gate)

[Back to the plan](README.md)

Parallelizable agent loop (one failing Tier A file per agent, leveraging Blood's sub-second incremental verification):

1. Pick the highest-leverage failing Tier A file from the scoreboard.
2. Minimize the first failing statement and confirm exact PostgreSQL 18 oracle output.
3. Classify: missing feature, engine bug, or legitimate Tier C/ledger candidate.
4. Fix the general behavior, add a shrinking PBT or `bt1_` regression test, and rerun Tier A.

Of the [core statements](../testing.md#the-core-statements), 93% must pass, set by the owner. The loop covers those too. Most of the others need features of Milestones 11 to 13.

Not split into parts, because it is one loop that ends when the numbers are reached. Some work in it can be seen in advance:

* **Small features that only a Tier A test needs** ([list](../audit/tier-a-dependencies.md#hidden-needs-in-the-other-tier-a-tests)): conversion from `LATIN1`, `EUC_JP` and `EUC_KR`, Unicode normalization, turning a stored view back into SQL, `ORDER BY ... USING`, and a view that depends on a primary key.
* **The first ledger entries,** for the eight statements of Tier A that print a plan ([which](../audit/tier-a-dependencies.md#hidden-needs-in-the-other-tier-a-tests)). The owner approves each.
* **A tool that breaks the code on purpose** ([climbing with agents](../testing.md#climbing-with-agents)), for the third criterion below.

## To decide with the owner

* Whether `cbrt`, `exp`, `ln`, `log10` and `power` on `float8` should match PostgreSQL also in the [last digit](../postgres-compatibility.md#the-session). Two ways are open: call the C library, which touches [ADR-0042](../decisions/0042-three-ffi-packages.md) and ties the results to its version, or translate its functions to Blood, after a look at their licences.

## Exit criteria

* [ ] 100% of Tier A passes in order-aware mode serially and under PostgreSQL's `parallel_schedule` concurrency, with the ledger empty or owner-approved.
* [ ] 93% of the core statements pass in order-aware mode, and CI fails if the share ever falls.
* [ ] Small deliberate changes to the engine have been tried in every package. Each one that no test noticed has led to a new test, or to a written reason why it does not matter.
* [ ] Strict-mode Tier A rate and full-suite (Tier A + B + C) pass rates publish on every commit.
