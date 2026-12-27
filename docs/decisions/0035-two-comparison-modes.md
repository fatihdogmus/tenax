---
status: accepted
date: 2026-12-24
decision-makers: owner
---

# ADR-0035: Compare test output twice: byte for byte, and with free row order

## Context and problem

PostgreSQL's regression tests are SQL scripts with expected output ([ADR-0033](0033-postgresql-test-suite.md)). SQL gives rows in no fixed
order unless the query says `ORDER BY`. The expected output still shows one order. When does the output of Tenax count as the same?

## Considered options

* **Two comparison modes**, both reported

No other options were written down.

## Decision

We chose **to judge every test file in two modes and to report both**:

* **Strict:** the output is the same byte for byte.
* **Order-aware:** rows may also come in another order, but only for a query without `ORDER BY` at the top or for the rows that
  `COPY table TO` writes, and only if everything else is the same.

Milestones are *gated* (they count as done) on the order-aware mode, because SQL gives no fixed order without `ORDER BY`. A difference that
is not about order must be fixed or be listed as accepted ([ADR-0036](0036-three-tiers.md)). Why the strict result is reported
too was not written down at the time.

The details are in [testing.md](../testing.md#comparison-modes) and in the [regression runner's README](../../testkit/README.md).

### Consequences

* Good, because Tenax does not fail a test only for a row order that SQL leaves open.
* Bad, because the runner needs rules of its own for when rows may be reordered. It asks PostgreSQL's parser (the part that reads SQL) which
  queries have no `ORDER BY`, and it looks at the shape of the printed table.
* Bad, because in doubt the comparison is strict. Output of `EXPLAIN`, `FETCH` and `EXECUTE`, for example, can fail on order alone.

### Confirmation

The runner has a self-test with expected files that are wrong on purpose, which shows that it fails when it must. CI, the checks that run on
every push, runs it. Milestone 6 has the exit criterion that the strict pass rate is published on every commit.

## More information

Written down after the fact, in December 2026. The decision first appears in commit `f6ac45d`.

Related: [ADR-0034](0034-postgresql-as-oracle.md) on PostgreSQL as the judge and [ADR-0043](0043-core-statements.md) on counting single
statements.
