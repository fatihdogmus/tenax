---
status: accepted
date: 2026-12-24
decision-makers: owner
amends: ADR-0029 (which error a query reports when its plan decides)
amended-by: ADR-0080
---

# ADR-0073: The planner never causes an error that the query as written does not have

## Context and problem

A planner likes to compute a condition early, for example before a join, because fewer rows are left afterwards. But some expressions can fail:
`CAST(val AS int)` fails on `'42.1'`. If it runs early, it can fail on a row that the join would have removed. So the same query succeeds or fails
depending on its plan. PostgreSQL has this problem too. With `(1, '42')` and `(2, '42.1')` in `t1`, and only `1` in `t2`, PostgreSQL 18.6 answers:

| Query | PostgreSQL 18.6 |
|---|---|
| `SELECT * FROM t1 JOIN t2 USING (id)` | One row, with `'42'` |
| The same with `WHERE CAST(val AS int) = 42` | Error about `'42.1'`, a row that is not in the join |

Its manual says that the order of evaluation is [not defined](https://www.postgresql.org/docs/18/sql-expressions.html#SYNTAX-EXPRESS-EVAL). Tenax filters early
even more often, to save trips over the network. What does it promise?

## Considered options

* **Never cause an error:** an expression that can fail is not computed for rows that the query as written would not reach
* **Copy PostgreSQL's plans,** so that the same queries fail
* **Promise nothing,** and let the plan decide

## Decision

We chose **never to cause an error**. "As written" means the plain plan: first the joins, then `WHERE`, then the rest.

* An expression may move to where it sees more rows only if none of its functions can fail or is volatile. PostgreSQL's catalog marks functions
  that never fail because of their arguments, as `proleakproof`: 345 functions in version 18.6. Tenax uses this mark.
* Within one `WHERE`, conditions that cannot fail run first.
* **Constants follow PostgreSQL exactly.** It computes them while planning, even in a branch of `CASE` that is never taken, and its regression suite
  expects the error.

The details are in [execution.md](../execution.md#planner).

### Consequences

* Good, because a query does not begin to fail when its plan changes.
* Good, because a test can check it without PostgreSQL: a plan may fail only where the plain plan fails too.
* Bad, because Tenax succeeds in some cases where PostgreSQL fails. If a regression test expects such an error, it needs an entry in the
  [ledger](../testing.md#the-ledger-testkitledgertoml), which the owner approves.
* Bad, because the mark is strict. For example, `=` on `numeric` does not have it, so some harmless conditions run later than they could.

### Confirmation

* Milestone 3: PostgreSQL's answers for constants that fail.
* Milestone 5: generated queries with values that fail, under every plan, and a fixed list of cases with PostgreSQL's answers.

## Pros and cons of the options

### Copy PostgreSQL's plans

* Good, because errors would agree in every case.
* Bad, because it is not possible: PostgreSQL's plans depend on its statistics and its costs.

### Promise nothing

* Good, because every condition can run early.
* Bad, because a query that worked for months can fail after an index is added.

## More information

* A PostgreSQL developer's [article](https://www.pgedge.com/blog/binary-ternary-or-is-it-actually-quaternary-logic-in-postgres-functions) on the missing
  mark for functions that can fail.
* CockroachDB uses the same mark for the same purpose, in
  [`volatility.go`](https://github.com/cockroachdb/cockroach/blob/v23.2.15/pkg/sql/sem/volatility/volatility.go).
* [Ye and others, 2026](https://i.cs.hku.hk/~bruno/papers/toplas26.pdf), section 6.5, lists queries whose errors depend on the plan.

Look at this record again if the strict mark makes real queries slow. Related: [ADR-0027](0027-rules-before-costs.md) on the planner.
