# Hermitage scenarios

Fourteen short stories about overlapping transactions, one for each anomaly that an isolation level may allow. They are adapted from
[Hermitage](https://github.com/ept/hermitage) by Martin Kleppmann, Copyright 2014, licensed under the
[Creative Commons Attribution 4.0 International License](https://creativecommons.org/licenses/by/4.0/). The source is `postgres.md` at the
commit in [docs/VERSIONS.md](../../docs/VERSIONS.md). The adapted files stay under that licence.

## What was changed

- Each scenario is a file for PostgreSQL's `isolationtester`, with named steps and without the comments on expected results.
- Each runs at Read Committed, Repeatable Read and Serializable, in this order. Hermitage shows most scenarios at one or two levels.
- `BEGIN ISOLATION LEVEL ...` replaces `begin; set transaction isolation level ...`, `ROLLBACK` replaces `abort`, and a transaction that
  failed ends with `COMMIT`, which then rolls back.
- Queries that can return several rows got `ORDER BY id`.
- A last session, `final`, reads the whole table when the others are done. It replaces the reads Hermitage has after the last commit.
- In `g0`, the read that T1 does after its own commit moved to a session `reader`, so that each session is one transaction.
- Hermitage's two scenarios for G-single with predicates are named `g-single-dependencies` and `g-single-write`. The example of Fekete et al. is
  `g2-two-edges`.

Nothing was left out: `isolationtester` can express every scenario in the source.

## Files

- `specs/`: the scenarios.
- `expected/`: what PostgreSQL 18.6 prints. It was recorded from the oracle, and then every result was compared with what Hermitage says.
  Hermitage tested PostgreSQL 9.3.5. There was no difference.
- `serial_orders.toml`: at which levels PostgreSQL's result fits no serial order. `g1b`, `g1c` and `otv` are in it, although Hermitage says that
  PostgreSQL prevents the anomalies they are named after. That is true, but their transactions also read a row twice or
  miss each other's writes, and no serial order explains that.

[testkit/README.md](../README.md#the-serial-order-check) explains how the check works.
