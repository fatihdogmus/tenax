# Milestone 5.3: Constraints & Foreign Keys

[Back to Milestone 5](milestone-5.md)

The protocol for foreign keys was proven in Milestone 2 ([rules](../transactions.md#foreign-keys)). This part uses it from SQL.

* **`CHECK` constraints,** also over several columns, so that two sessions which change different columns of one row cannot break the rule together.
* **`FOREIGN KEY`** with referential actions (`CASCADE`, `SET NULL`, `SET DEFAULT`, `RESTRICT`), several keys on one table, a table that references itself, and a parent that is found through a [unique index instead of its primary key](../transactions.md#foreign-keys).
* **Deferred checks** at `COMMIT` (`DEFERRABLE`, `SET CONSTRAINTS`, [deferrable foreign keys](../choices.md#deferrable-foreign-keys-in-phase-1)). With them, the last open criterion of [Milestone 1](milestone-1.md) can be met.
* **Adding a constraint** to a table with rows checks them in the same transaction, until [Milestone 8](milestone-8.md) does it online.
* **The error comes first that PostgreSQL would report first,** with all checks of a statement [sent together](../execution.md#the-read-queue).
* **The proof grows** by what it [leaves out so far](../transactions.md#foreign-keys): deferred checks, `SET DEFAULT`, self-references and several keys at once.
* **Tests to adopt:** CockroachDB's `check_constraints`, YugabyteDB's `ddl_txn_isolation` and `ddl_txn_fk`, and three of its isolation specs, in which two sessions try to break a rule together: `fk-relationship`, `check-constraint-locking` and `fk_triggers_use_latest_snapshot`. In the last one, 16 of 37 permutations defer constraints. From PostgreSQL, `fk-contention` and `update-locked-tuple` of [group 1](../audit/isolation-specs.md#group-1-true-as-it-is).

## Exit criteria

* [ ] In the core files about constraints and foreign keys, every core statement passes in order-aware mode that needs only features built by now, except those that depend on an earlier Tier B statement. Each exception is listed with its reason.
* [ ] Generated statements that insert, move and delete several related rows at once give the same rows and the same first error as PostgreSQL 18. They include the same key twice, `ON CONFLICT`, several changes in one `WITH`, and cascades that meet in one row.
* [ ] Generated SQL of several sessions, with unique and foreign keys, cascades, `ON CONFLICT` and savepoints, agrees with its replay on PostgreSQL. The check fails when an index entry, a cascade or a conflict range is left out on purpose.
* [ ] Multi-node Blood DST passes for constraints: sessions add, move and delete parents and children, and update different columns of one `CHECK` rule, under faults. No child is ever left without its parent, no stored row breaks a `CHECK` or `NOT NULL` rule, and adding a child never fails because a parent's other columns changed. Deleting a parent never fails because children of other parents changed, also without an index on the foreign key.
* [ ] Generated statements with deferred foreign keys, savepoints and `SET CONSTRAINTS` give the same rows and errors as PostgreSQL 18. The check fails when a check that was rolled back still runs, and when one that is due is forgotten.
* [ ] The data checker finds a child without its parent that was made on purpose, and finds nothing after every regression file, simulation and cluster test.
* [ ] The entry of `foreign_key` in `testkit/given_up.toml`, which waits for foreign keys on temporary tables, is gone.
