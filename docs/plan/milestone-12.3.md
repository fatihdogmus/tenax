# Milestone 12.3: Window Functions & Analytics

[Back to Milestone 12](milestone-12.md)

* **Window functions,** begun with `row_number()` in [Milestone 5.5](milestone-5.5.md): `OVER`, `PARTITION BY`, `ORDER BY`, named windows, and frame clauses `ROWS`/`RANGE`/`GROUPS` with `EXCLUDE`.
* **Aggregates:** `FILTER`, `DISTINCT` and `ORDER BY` inside of aggregates, and `WITHIN GROUP` ordered-set aggregates.
* **Several groupings at once:** `GROUPING SETS`, `CUBE` and `ROLLUP`.
* **Functions that return sets** in the list of results, in PostgreSQL's order of evaluation.
* Frames that keep many rows count towards the memory budget of the statement.

## Exit criteria

* [ ] In the Tier B test files about window functions, grouping sets and ordered-set aggregates, every statement passes in order-aware mode that needs only features built by now. Each exception is listed with its reason.
* [ ] `std.Tape`-shrunk differential fuzzing extended to window functions, grouping sets, CTEs, and `JSONB`/array queries runs clean against the oracle.
