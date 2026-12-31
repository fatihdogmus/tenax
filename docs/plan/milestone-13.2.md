# Milestone 13.2: The Rest of Tier B

[Back to Milestone 13](milestone-13.md)

The [audit](../audit/tier-a-dependencies.md#decisions-of-the-owner) put these features into Tier B because no milestone of Phase 1 builds them. [regression-features.md](../audit/regression-features.md#features) says how many tests use each. Most are independent of each other, so they suit several agents.

* **Types:** `timetz`, `bit` and `varbit`, `money`, `xml`, the geometric types with their functions, and `xid`, `xid8`, `pg_lsn` and `pg_snapshot`.
* **Objects made by users:** aggregates, operators, operator classes and families, casts, base types, and conversions between encodings.
* **Queries:** `TABLESAMPLE`, and `SEARCH` and `CYCLE` in recursive queries.
<<<<<<< Updated upstream
* **Constraints:** `UNIQUE` and `PRIMARY KEY` that are checked at `COMMIT`, and keys and foreign keys over ranges (`WITHOUT OVERLAPS`, `PERIOD`). PostgreSQL builds the latter on GiST indexes, which Tenax does not have, so they need a way of their own.
* **Deferrable keys:** they come with their part of `SET CONSTRAINTS`. The index of a deferrable key proves nothing about uniqueness, as in PostgreSQL (`pg_index.indimmediate` is false), also when no check is pending, since one that is pending lets a lookup by the key return two rows. So it must not count in `unique_keys_of`, in the removal of a `LEFT JOIN`, in lookups that expect one row, or in `GROUP BY` on a primary key (`42803`), and it can be neither the parent key of a foreign key nor an arbiter of `ON CONFLICT`, not even of `DO NOTHING` without a target (both `55000`).
=======
* **Constraints:** `UNIQUE` and `PRIMARY KEY` that are checked at `COMMIT`, and keys and foreign keys over ranges (`WITHOUT OVERLAPS`, `PERIOD`). PostgreSQL builds the latter on GiST indexes, which Tenax does not have, so they need a way of their own. `EXCLUDE` constraints, such as "no two bookings of one room overlap", need the same.
* **`COPY` of a query that writes:** `COPY (INSERT ... RETURNING ...) TO`, also with `UPDATE`, `DELETE` and a `WITH` that writes.
>>>>>>> Stashed changes
* **Large objects** (`lo_*`), stored in pieces like large rows.
* **Event triggers,** and `ALTER SYSTEM`, `ALTER DATABASE` and the other settings of a server or database.
* **`psql`:** the remaining listings.

## To decide with the owner

* Whether a feature here is worth building, or its tests move to Tier C. Only the owner may move them. Candidates are `money`, large objects and `xml`, which applications rarely use.

## Exit criteria

* [ ] The ranked list of what to fix next holds no missing feature of Tier B any more, only wrong answers.
* [ ] Algebraic hash/equality PBT and wire text-vs-binary PBT pass against PostgreSQL 18 for all types of this part.
* [ ] Multi-node Blood DST passes for keys over ranges: two sessions never both commit rows that overlap.
