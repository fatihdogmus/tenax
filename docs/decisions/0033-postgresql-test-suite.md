---
status: accepted
date: 2026-12-24
decision-makers: owner
---

# ADR-0033: Measure compatibility with PostgreSQL's own tests, unchanged

## Context and problem

Applications connect to Tenax as if to PostgreSQL, so we need to measure how close Tenax is to it. PostgreSQL ships a *regression suite*:
SQL scripts, each with the output that PostgreSQL must print. What do we measure against, and may we change it?

## Considered options

* **PostgreSQL's own regression suite, copied into the repository and never changed**

No other options were written down.

## Decision

We chose **PostgreSQL's own regression suite, unchanged**, because it checks exact compatibility of SQL, types and errors against the output
that PostgreSQL itself expects.

* The suite is copied into the repository, with a SHA-256 *checksum* (a fingerprint of the content) for each file.
* CI, the checks that run on every push, fails if a file changes.

Why the files may never be changed was not written down at the time.

The details are in [testing.md](../testing.md#the-nine-layers) and in the [regression runner's README](../../testkit/README.md).

### Consequences

* Good, because nobody can change an expected result without CI noticing.
* Bad, because the suite only checks a single server. It says nothing about several nodes or about failures, so other kinds of tests are
  needed ([ADR-0037](0037-generated-input-and-simulation.md), [real clusters early](../choices.md#real-clusters-early)).
* Bad, because a difference that we accept cannot be fixed in the expected file. It has to be listed separately
  ([ADR-0036](0036-three-tiers.md)).
* Bad, because moving to another PostgreSQL version means replacing the whole copy and writing all checksums anew.

### Confirmation

CI checks that no copied file was changed, added or deleted. The runner refuses to start if a file is not as PostgreSQL released it.
Milestone 0 has the exit criterion that CI fails at once if a file of the suite is modified.

## More information

Written down after the fact, in December 2026. The decision first appears in commit `f6ac45d`.

Related: [ADR-0034](0034-postgresql-as-oracle.md) on PostgreSQL as the judge of unclear behaviour,
[ADR-0035](0035-two-comparison-modes.md) on how output is compared, and [borrowed tests](../choices.md#borrowed-tests) on tests from other databases.
