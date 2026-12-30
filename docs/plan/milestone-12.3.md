# Milestone 12.3: Window Functions & Analytics

[Back to Milestone 12](milestone-12.md)

* **Window functions,** begun with `row_number()` in [Milestone 5.5](milestone-5.5.md): `OVER`, `PARTITION BY`, `ORDER BY`, named windows, and frame clauses `ROWS`/`RANGE`/`GROUPS` with `EXCLUDE`.
* **Aggregates:** `FILTER`, `DISTINCT` and `ORDER BY` inside of aggregates, and `WITHIN GROUP` ordered-set aggregates.
* **Several groupings at once:** `GROUPING SETS`, `CUBE` and `ROLLUP`. `GROUP BY ()` gives one row even without input, so `EXISTS (SELECT 1 FROM oc WHERE oc.y = ob.y GROUP BY ())` is always true and must not turn an outer join into an inner one.
* **Functions that return sets** in the list of results, in PostgreSQL's order of evaluation.
* Frames that keep many rows count towards the memory budget of the statement.
* **Look at [blood_sql](https://github.com/pauldix/blood_sql) first,** a fast analytical engine in Blood under the Apache License 2.0: its [windows, groupings and sorts](https://github.com/pauldix/blood_sql/blob/adf9c34/docs/execution.md), and how it [searches for wrong results](https://github.com/pauldix/blood_sql/blob/adf9c34/docs/benchmarks.md#searching-for-wrong-results). It follows DataFusion and not PostgreSQL, so take methods from it and never behaviour. Ported code gets an entry in `NOTICE`.

## Exit criteria

* [ ] In the Tier B test files about window functions, grouping sets and ordered-set aggregates, every statement passes in order-aware mode that needs only features built by now. Each exception is listed with its reason.
* [ ] `std.Tape`-shrunk differential fuzzing extended to window functions, grouping sets, CTEs, and `JSONB`/array queries runs clean against the oracle.
