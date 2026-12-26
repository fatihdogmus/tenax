---
status: accepted
date: 2026-12-24
decision-makers: owner
amends: ADR-0020 (which writes a statement sees)
---

# ADR-0062: Queries see the writes of earlier commands, checks see the latest write

## Context and problem

A transaction keeps its writes in memory until `COMMIT`. [ADR-0020](0020-write-buffer.md) says that a statement sees the writes of earlier
statements and never its own, so that `INSERT INTO t SELECT * FROM t` ends. That is right for queries. It is wrong for *checks*, such as "does this
key exist already?": `INSERT INTO t VALUES (1), (1)` would store one row without an error, and deleting a parent together with its children
would fail although nothing is wrong. Which writes does each part of a statement see?

## Decision drivers

* The same result and the same error as PostgreSQL.
* One rule that also covers cascades, functions and triggers, which come later.
* The simple reference database of the tests can follow the same rule.

## Considered options

* **A number per command for queries, and the latest write for checks**
* **The rule of ADR-0020 for everything**
* **Finish all writes first, then check** at the end of the statement

## Decision

We chose **a number per command for queries, and the latest write for checks**, because this is how PostgreSQL works, and it needs one counter.

* Every *command* gets the next number of its transaction, and its writes carry it. A command is a statement of the client, a cascading action of a
  foreign key, or a statement inside a function or trigger.
* A query sees writes with a lower number than its own. A half-read result keeps the number it began with.
* One exception: the writes of an `INSERT`, `UPDATE` or `DELETE` with `RETURNING` whose rows were fetched only in part stay invisible to other
  commands until a later command has ended, as in PostgreSQL.
* A check for a unique key, for `ON CONFLICT` or for a foreign key sees the latest write, also one of its own command.
* Before a command changes a row, it looks at who wrote it last. If it was the same command, the row is left alone, or the statement fails where
  PostgreSQL does.

The rest of ADR-0020 stays: the buffer, the savepoints, and what `ROLLBACK TO SAVEPOINT` keeps. The rules are in
[transactions.md](../transactions.md#writes-and-savepoints).

### Consequences

* Good, because ordinary SQL gets PostgreSQL's answers: duplicates inside one `INSERT`, moving keys, `ON CONFLICT` with the same key twice.
* Good, because cascades, functions and triggers need no rule of their own later.
* Good, because a savepoint becomes a value of the same counter.
* Bad, because the buffer must keep an older version of a key as long as a query or a savepoint can still need it.
* Bad, because every change of a row costs one more look into the buffer.
* Bad, because rows are processed in another order than in PostgreSQL. `UPDATE t SET id = id + 1` checks row by row, so it can fail in one system
  and succeed in the other. PostgreSQL's manual warns about this statement. Tests must not depend on it.

### Confirmation

* Milestone 2: the generated test of transactions and savepoints uses the same rules in its reference database, and it fails when checks do not
  see their own command.
* Milestones 3 and 5: the statements in the table below give the result of PostgreSQL 18.

## Pros and cons of the options

### The rule of ADR-0020 for everything

* Good, because it is one sentence.
* Bad, because it gives false errors, misses real ones and loses updates (table below).

### Finish all writes first, then check

* Good, because the result does not depend on the order of the rows.
* Bad, because PostgreSQL checks unique keys row by row, and reports the first row that fails.
* Bad, because `ON CONFLICT` has to know the answer before it writes.

## More information

The second column was run on PostgreSQL 18.6. The third follows from the rule, because there is no engine yet:

| Statement | PostgreSQL | With ADR-0020's rule |
|---|---|---|
| `INSERT INTO t VALUES (1), (1)` | `23505` | no error, one row is lost |
| `UPDATE t SET id = id - 1` on 1, 2, 3, processed in this order | works | false `23505` |
| `INSERT ... VALUES (1), (1) ON CONFLICT DO UPDATE` | `21000` | an update is lost |
| `INSERT` of a child before its parent in one statement | works | false `23503` |
| `DELETE` of a parent and its children in one statement | works | false `23503` |

* PostgreSQL 18 manual: [CREATE TABLE](https://www.postgresql.org/docs/18/sql-createtable.html), "Non-Deferred Uniqueness Constraints";
  [visibility in triggers](https://www.postgresql.org/docs/18/trigger-datachanges.html), 37.2;
  [functions](https://www.postgresql.org/docs/18/xfunc-volatility.html), 36.7; [`WITH`](https://www.postgresql.org/docs/18/queries-with.html), 7.8.4.
* PostgreSQL source, `nodeModifyTable.c` (18): the order of the checks, and error `21000` for `ON CONFLICT`.
* CockroachDB (at `v23.2.15`, read for ideas) came to the same split between queries and checks:
  [SQL step-wise execution](https://raw.githubusercontent.com/cockroachdb/cockroach/v23.2.15/docs/RFCS/20191014_halloween.md).
* Look again if a generated comparison with PostgreSQL finds a case that one number per command cannot explain.
