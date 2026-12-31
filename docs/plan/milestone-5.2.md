# Milestone 5.2: Joins, Grouping & Subqueries

[Back to Milestone 5](milestone-5.md)

* **Joins:** nested loop, index nested loop that looks up many rows at once through the [read queue](../execution.md#the-read-queue), hash join and merge join; inner, outer, semi and anti joins, `LATERAL`, and the order of joins by [fixed rules](../decisions/0027-rules-before-costs.md).
* **The side that ends first is kept:** an inner join reads both sides in turn and hashes the one that ends first, so a small table joins a large one wherever it is written.
* **Outer joins keep the smaller side too:** when the side whose rows must all appear is the one kept, the join remembers which of its rows found a match, and gives the others, filled with NULLs, at the end. `LEFT`, `RIGHT` and `FULL`. `EXISTS`, `IN` and `NOT EXISTS` the same way, and the first two stop reading once every kept row has a match. `NOT IN` is no join and still has to hold the rows of its subquery.
* **Conditions that reach a `FULL JOIN` where they do in PostgreSQL,** also from a `HAVING`, and through `DISTINCT`, `ORDER BY`, `GROUP BY`, `UNION` and `INTERSECT` in a subquery. One difference stays: a condition that PostgreSQL derives from two others, as `s.x = 1` from `s.x = c.id AND c.id = 1`, does not reach it. Tenax then refuses the join and never gives wrong rows.
* **Volatile functions run as often as in PostgreSQL** wherever that does not depend on its plan, so `nextval` hands out the same numbers in any place of a query. What stays different: `nextval` is refused (`0A000`) in every `ON` of a `FROM` that holds an outer join, compared with a subquery (`IN`, `ANY`, `ALL`), in `ON CONFLICT`, and in `LIMIT` or `OFFSET` with row locks. An outer join whose `ON` holds a drawing subquery without an outer column, and that finds no pair, draws once instead of never. `< ANY` and the like read the whole of a drawing list without an outer column. A condition that can fail stays above a subquery with a drawn column, so more numbers are drawn. A view or subquery in `FROM` whose column reads a sequence's state, selected after `nextval` of the same sequence, reads it before the number of that row is drawn.
* **Values known only while the statement runs:** the value of a subquery that does not depend on the row around it becomes a key range, and `IN` and `NOT IN` over a computed column find their rows by key.
* **`UPDATE ... FROM` and `DELETE ... USING`,** which Keycloak sends, also with subqueries. `UPDATE ... SET (a, b) = (SELECT ...)`, and `RETURNING` with `old` and `new`.
* **Grouping:** `GROUP BY`, aggregates, `HAVING`, `DISTINCT` and `DISTINCT ON`.
* **Set operations:** `UNION`, `INTERSECT` and `EXCEPT`, with the types that PostgreSQL gives their columns.
* **Subqueries,** scalar and correlated, in `WHERE`, `FROM` and the list of results, and `IN` and `EXISTS`.
* **CTEs:** `WITH` and `WITH RECURSIVE`, also with `INSERT`, `UPDATE` and `DELETE` inside. All parts of one `WITH` share [one command number](../transactions.md#writes-and-savepoints).
* **Memory:** sorts, hash tables and materialized results count towards the budget of the statement, and end it with `53200` instead of ending the server.
* **Tests to adopt:** CockroachDB's `lookup_join`, `union` and `decimal`.

## Exit criteria

* [x] In the core files about joins, aggregates, subqueries, `WITH` and set operations, every core statement passes in order-aware mode that needs only features built by now, except those that depend on an earlier Tier B statement. Each exception is listed with its reason.
* [x] The metamorphic planner properties of [5.1](milestone-5.1.md) hold for joins, grouping and subqueries too, and every kind of join gives the same rows for the same query.
* [x] `std.Tape`-shrunk differential fuzzing extended to joins, aggregates, and subqueries runs clean against the oracle.
* [x] No plan fails where the [plain plan](../execution.md#expressions-that-can-fail) of the same query succeeds for every order of its rows, for generated queries whose data holds values that cannot be converted. The [fixed cases](../testing.md#generated-sql) give PostgreSQL's answers. The check fails when a condition that can fail is moved below a join.
* [x] A join that finds many rows by an index waits in one task, and its trips to FoundationDB do not grow with each single row.
