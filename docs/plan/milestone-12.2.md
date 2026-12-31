# Milestone 12.2: Triggers, Views & `MERGE`

[Back to Milestone 12](milestone-12.md)

* **Triggers** (`BEFORE`/`AFTER`, `ROW`/`STATEMENT`, `INSTEAD OF`, transition tables, constraint triggers) executing atomically inside the statement's write buffer. A row that a later command has changed gives `27000`, as [transactions.md](../transactions.md#writes-and-savepoints) says.
* **Views that can be changed,** by themselves or through `INSTEAD OF`, with `CHECK OPTION`. Also views whose query locks rows with `FOR UPDATE`.
* **Rules** (`CREATE RULE`), which 20 files of PostgreSQL's tests use.
* **Materialized views** (`REFRESH MATERIALIZED VIEW`). A refresh writes everything at once, so above [the limit of one transaction](../transactions.md#limits-and-copy) it fails and changes nothing.
* **Generated columns,** stored and virtual.
* **`MERGE`,** with the same errors for a row that is hit twice as PostgreSQL.
* **Tests to adopt:** CockroachDB's `check_constraints`, its part "Check constraints on computed columns", when generated columns are built.

## Exit criteria

* [ ] In the Tier B test files about triggers, views, rules, generated columns and `MERGE`, every statement passes in order-aware mode that needs only features built by now. Each exception is listed with its reason.
* [ ] Generated statements on tables with triggers, foreign keys with actions, and generated columns run everything in PostgreSQL's order and leave the same rows.
* [ ] The isolation spec `matview-write-skew` of [group 1](../audit/isolation-specs.md#group-1-true-as-it-is), and those of group 2 about triggers and `MERGE`, pass under the rules of [ADR-0060](../decisions/0060-judge-tenax-by-commit-order.md).
* [ ] Foreign keys are checked in the order of their triggers, and the generated queries draw a key that is enforced after a younger one.
