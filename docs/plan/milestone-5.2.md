# Milestone 5.2: Joins, Grouping & Subqueries

[Back to Milestone 5](milestone-5.md)

* **Joins:** nested loop, index nested loop that looks up many rows at once through the [read queue](../execution.md#the-read-queue), hash join and merge join; inner, outer, semi and anti joins, `LATERAL`, and the order of joins by [fixed rules](../decisions/0027-rules-before-costs.md).
* **`UPDATE ... FROM` and `DELETE ... USING`,** which Keycloak sends, also with subqueries. `UPDATE ... SET (a, b) = (SELECT ...)`, and `RETURNING` with `old` and `new`.
* **Grouping:** `GROUP BY`, aggregates, `HAVING`, `DISTINCT` and `DISTINCT ON`.
* **Set operations:** `UNION`, `INTERSECT` and `EXCEPT`, with the types that PostgreSQL gives their columns.
* **Subqueries,** scalar and correlated, in `WHERE`, `FROM` and the list of results, and `IN` and `EXISTS`.
* **CTEs:** `WITH` and `WITH RECURSIVE`, also with `INSERT`, `UPDATE` and `DELETE` inside. All parts of one `WITH` share [one command number](../transactions.md#writes-and-savepoints).
* **Memory:** sorts, hash tables and materialized results count towards the budget of the statement, and end it with `53200` instead of ending the server.
* **Tests to adopt:** CockroachDB's `lookup_join`, `union` and `decimal`.

## To decide with the owner

* Choose between joins with FoundationDB's estimate of a range's size.
* Turn outer joins into inner joins only with a small table of proven rules.

## Exit criteria

* [ ] In the core files about joins, aggregates, subqueries, `WITH` and set operations, every core statement passes in order-aware mode that needs only features built by now, except those that depend on an earlier Tier B statement. Each exception is listed with its reason.
* [ ] The metamorphic planner properties of [5.1](milestone-5.1.md) hold for joins, grouping and subqueries too, and every kind of join gives the same rows for the same query.
* [ ] `std.Tape`-shrunk differential fuzzing extended to joins, aggregates, and subqueries runs clean against the oracle.
* [ ] No plan fails where the [plain plan](../execution.md#expressions-that-can-fail) of the same query succeeds, for generated queries whose data holds values that cannot be converted. The [fixed cases](../testing.md#generated-sql) give PostgreSQL's answers. The check fails when a condition that can fail is moved below a join.
* [ ] A join that finds many rows by an index waits in one task, and its trips to FoundationDB do not grow with each single row.
