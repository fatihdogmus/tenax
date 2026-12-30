# Milestone 5.1: Indexes & Uniqueness

[Back to Milestone 5](milestone-5.md)

* **Secondary and unique B-tree indexes** (composite, expression, partial, `INCLUDE` covering columns), transactionally maintained in the same FDB transaction as row writes.
* **`CREATE INDEX` on a table with rows** fills the index in the same transaction. A table that is too large for that fails with `54000` until [Milestone 8](milestone-8.md). `CONCURRENTLY` is accepted and works like the ordinary command, because Gitea and Keycloak [send it](../audit/application-sql.md#other-things-to-know). `ALTER INDEX ... RENAME` works too.
* **`UNIQUE` constraints and `INSERT ... ON CONFLICT`** see the [latest write](../transactions.md#writes-and-savepoints), also one of their own command ([ADR-0062](../decisions/0062-checks-see-the-latest-write.md)). Deferrable ones stay in Phase 3.
* **Planner:** choose an index by [fixed rules](../decisions/0027-rules-before-costs.md), scan only the index when it holds all columns, and read an index backwards.
* **`ORDER BY (a, b)` and `ORDER BY ROW(a, b)`,** also inside aggregates, which an index on `(a, b)` serves. Only a row that is written there: sorting by a stored or computed row comes in [11.1](milestone-11.1.md).
* **The data checker** that runs after every test ([climbing with agents](../testing.md#climbing-with-agents)). It begins with indexes and learns foreign keys in [5.3](milestone-5.3.md).
* **Tests to adopt:** CockroachDB's `partial_index`, `upsert`, `select_index` and `order_by`, YugabyteDB's `ddl_txn_indices`, and the isolation specs about unique keys, partial indexes and `ON CONFLICT` of [group 2](../audit/isolation-specs.md#group-2-judged-by-serial-orders). `partial_index` also needs `ADD PRIMARY KEY` and enters with [5.3](milestone-5.3.md). `upsert` also needs `SERIAL` and enters with [5.4](milestone-5.4.md).

## Exit criteria

* [x] In the core files about B-tree indexes and `ON CONFLICT`, every core statement passes in order-aware mode that needs only features built by now, except those that depend on an earlier Tier B statement. Each exception is listed with its reason.
* [x] **Metamorphic planner PBT** passes: `SeqScan(Q) ≡ IndexScan(Q) ≡ IndexOnlyScan(Q)` plus SQLancer-style **TLP** (Ternary Logic Partitioning) and **NoREC** properties across `std.Tape`-generated schemas and queries on one table. The generated data holds values that are equal but look different, and results are compared as text.
* [x] For a fixed list of query shapes, a test states how many keys Tenax may read: equality on the first columns, equality and one range, `IN`, `OR` over two indexes, `ORDER BY ... LIMIT` forwards and backwards, `(a, b) < ($1, $2)`, `LIKE 'abc%'`, `lower(x) = $1`, `IS NULL`, a partial index, and a filter that may be switched off with `NULL`. Whichever plan is chosen, a change that would alter the answer causes a conflict.
* [x] Multi-node Blood DST passes for unique-index contention: two sessions never both commit the same key, and no needless `40001` appears.
* [x] The data checker finds an index entry that was removed, added or changed on purpose, and finds nothing after every regression file, simulation and cluster test. The generators draw the [cases that damaged real indexes](../testing.md#climbing-with-agents).
