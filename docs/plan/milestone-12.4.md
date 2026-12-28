# Milestone 12.4: Inheritance & Partitioning

[Back to Milestone 12](milestone-12.md)

* **Table inheritance** (`INHERITS`), which `test_setup` could only [note](milestone-3.4.md): reading a parent now returns the rows of its children. PostgreSQL builds partitions on it, and 67 of its test files use it.
* **Declarative table partitioning** (`RANGE`, `LIST`, `HASH` partition routing, default partitions, partition pruning), with indexes, foreign keys, triggers and identity columns that belong to the whole table. A row whose partition key changes moves.
* **`ATTACH`/`DETACH PARTITION`** via [online schema changes](../catalog.md#online-schema-changes), because checking the rows of a large partition does not fit into one transaction.

## To decide with the owner

* Let `CREATE EXTENSION pgcrypto` succeed, for Umami, and refuse only the functions that are missing.
* Make `CREATE DATABASE ... TEMPLATE` fast: the tests of Synapse create 4,034 copies.

## Exit criteria

* [ ] In the Tier B test files about inheritance and partitioning, and in all others of Milestone 12, every statement passes in order-aware mode that needs only features built by now. Each exception is listed with its reason.
* [ ] The metamorphic planner property holds for partitions: a table that is cut into partitions gives the same rows as one that is not, with and without pruning.
* [ ] Multi-node Blood DST passes for concurrent `ATTACH`/`DETACH PARTITION` under partitions of the network. No row is ever lost or seen twice.
* [ ] `std.Tape`-shrunk differential fuzzing covers triggers and partitions too, and runs clean against the oracle.
* [ ] The entries of `updatable_views` in `testkit/given_up.toml`, which wait for `INHERITS`, are gone.
* [ ] The entries of `constraints`, `identity` and `triggers` there that wait for partitions are gone too. The one of `triggers` (line 2665) drops a partitioned table. It passed by accident while foreign keys were missing, because an earlier `DROP TABLE` then failed and left a table of the same name.
* [ ] The tests of Umami and Synapse, and Temporal with its search database, give the same results as on PostgreSQL 18.
