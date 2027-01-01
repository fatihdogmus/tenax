# Milestone 13.4: Tier B Regression Climb

[Back to Milestone 13](milestone-13.md)

* Execute the parallel agent regression climb across all remaining **Tier B** test files, with the loop of [Milestone 6](milestone-6.md).
* Many files of Tier B were left with exceptions by earlier parts, because they mix features. Each of those lists must be empty at the end.
* Small features that only these tests need, and that no earlier part builds: `UNLOGGED` tables and sequences, `pg_sequences`, `pg_sequence_last_value`, `pg_sequence_parameters`, `pg_get_sequence_data`, `ALTER SCHEMA ... RENAME TO`, temporary tables, views and their schema in `pg_class` and the other tables of the catalog, `pg_table_size` and its relatives with the estimate of FoundationDB, PostgreSQL's own rows of `pg_description`, the notice about a name in a statement that is cut to 63 bytes, finding by its bare name a type or function that somebody created in `pg_catalog` or moved there, and refusing an index over an `IN` list of dates and times of different types, or an ordered row comparison of them, also if every value in it is `NULL`.
* **Very long lists of calls that run in the written order:** thousands of entries in one list that mix calls of sequence or advisory lock functions with subqueries, such as `SELECT nextval('s'), (SELECT last_value FROM s), ...`, or whose calls use each other's results, and a `CASE`, `COALESCE`, `AND` or `OR` with such a call in every part. The same holds for thousands of conditions with a volatile subquery, of window calls, and of subqueries compared with another subquery. The executor runs the whole list as one operator, instead of one operator below the other for each [change in the order](../execution.md#expressions-that-can-fail), so its length costs neither depth nor more than its share of memory.
* Binding a statement with very many `EXISTS` conditions takes time that grows with the square of their number; this milestone makes it grow with their number.
* The isolation specs of [groups 2 and 3](../audit/isolation-specs.md#group-2-judged-by-serial-orders) that need Phase 3 join, under the rules that hold for Tenax.

## To decide with the owner

* What to do about line 188 of `float8`. Several rows of a table without a key cause an error there, and because such rows are stored [in random order](../decisions/0010-rows-by-primary-key.md), it is not always the error that PostgreSQL reports first. Until then `testkit/given_up.toml` accepts both, but the file `float8` cannot pass reliably. An entry in the [ledger](../testing.md#the-ledger-testkitledgertoml) is one way.

## Exit criteria

* [ ] **100% of Tier A + Tier B** passes in order-aware mode (serially and in parallel) with frozen expected files and an empty or owner-approved ledger.
* [ ] The owner has looked again at every entry left in `testkit/given_up.toml`, such as those of `prepared_xacts`, and each reason still holds.
* [ ] Line 188 of `float8` is settled, and the file passes in every run.
* [ ] Each form of a very long list of calls gives the rows and numbers of PostgreSQL wherever PostgreSQL has an answer, and time and memory grow with its length, not faster.
* [ ] The rate on newly generated queries has not fallen during the climb.
* [ ] All isolation specs of groups 1 to 3 pass under the rules of [ADR-0060](../decisions/0060-judge-tenax-by-commit-order.md) and the owner's rule for group 3.
