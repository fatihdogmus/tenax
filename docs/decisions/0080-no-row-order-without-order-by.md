---
status: accepted
date: 2026-12-30
decision-makers: owner
amends: ADR-0073 (which rows the query as written reaches first)
---

# ADR-0080: Without `ORDER BY` a query promises no row order, so the planner may choose any

## Context and problem

[ADR-0073](0073-the-planner-causes-no-errors.md) says that a plan may fail only where the plain plan fails too. The plain plan reads a table in the
order of its key. Read strictly, this fixes the row order wherever it can change an error or a value, although the query asks for no order:

| Query, with an index on `day` | What depends on the order of the rows |
|---|---|
| `SELECT id, cents + 1 FROM sales WHERE day > 500 LIMIT 100` | Whether one of the first 100 rows overflows |
| `SELECT sum(amount) FROM sales WHERE day > 500`, with `amount` a `float8` | The last digits, and an overflow on the way |
| `SELECT string_agg(note, ',') FROM sales WHERE day > 500` | The order of the texts |
| `... WHERE id IN (SELECT cents + 1 FROM sales WHERE day > 500)` | Whether the search ends before a row that overflows |

An index gives the rows in another order. So Tenax read the whole table for each of these queries, and joined tables in the written order. That is
slow, it gets slower as the table grows, and it conflicts with every write to the table. PostgreSQL uses the index. What does a query without
`ORDER BY` promise?

## Considered options

* **No order:** the planner may read and join rows in any order
* **The order of the plain plan,** wherever another one could show another error or value
* **No order for values, but the order of the plain plan for errors**

## Decision

We chose **no order**. The plain plan has no row order either, unless the query asks for one. So a plan may fail only where the plain plan fails for *some*
order of its rows.

* This holds for the rows of a table, of a join and of a subquery, with `LIMIT`, `DISTINCT ON`, aggregates, `IN`, `EXISTS` and `UPDATE ... FROM`.
* An `ORDER BY` holds as it is written, also inside an aggregate. Rows that it leaves equal may come in any order.
* **The rest of ADR-0073 stays.** An expression that can fail is still never computed for a row that the query as written cannot reach in any order,
  such as a row that a join or an earlier condition removes.
* **An `UPDATE` that changes a unique key still meets its rows in the order of the table's key.** `SET id = id - 1` succeeds or fails by that order, so the
  same statement must not begin to fail when an index is added. It may find its rows through any index, and sorts them before it writes.

The details are in [execution.md](../execution.md#planner).

### Consequences

* Good, because an index and the best order of a join serve these queries as they serve all others.
* Good, because such a query reads, and conflicts on, only the rows that it needs.
* Good, because the planner needs no rule about where the order matters.
* Bad, because the last digits of a sum of floats, the order inside a `string_agg`, or the rows that a `LIMIT` picks can change when an index is
  added. PostgreSQL has this too.
* Bad, because a query with a `LIMIT` and an expression that fails for some rows can begin to fail when its plan changes. An `ORDER BY` over a unique key
  prevents it.
* Bad, because a test can no longer compare such answers with those of the plain plan as they are. It must judge them by what some order allows.

### Confirmation

* Generated queries under every plan: a plan may fail only if the plain plan fails when it reads all rows, and rows picked by a `LIMIT` must be rows of
  the query without it.
* A fixed list of query shapes with the keys that Tenax may read, among them the four queries above.
* Generated `UPDATE`s of unique keys through an index succeed and fail as under the plain plan.

## Pros and cons of the options

### The order of the plain plan

* Good, because every plan gives the same answer, bit by bit, and tests can compare them directly.
* Bad, because common queries read whole tables.
* Bad, because it keeps a promise that SQL does not make and that PostgreSQL's users cannot expect.

### No order for values, but the order of the plain plan for errors

* Good, because sums of floats become fast, and no query begins to fail.
* Bad, because every expression that can overflow, even `cents + 1`, still keeps a query with a `LIMIT` or in an `IN` from its index.

## More information

* PostgreSQL's manual: without `ORDER BY`, rows come
  [in an unspecified order](https://www.postgresql.org/docs/18/queries-order.html), a `LIMIT` gives
  [an unpredictable subset](https://www.postgresql.org/docs/18/queries-limit.html), and `UPDATE ... FROM` uses
  [one of several matching rows, not readily predictable](https://www.postgresql.org/docs/18/sql-update.html).
* Related: [ADR-0027](0027-rules-before-costs.md) on the planner.
