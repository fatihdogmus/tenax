# Milestone 13.4: Tier B Regression Climb

[Back to Milestone 13](milestone-13.md)

* Execute the parallel agent regression climb across all remaining **Tier B** test files, with the loop of [Milestone 6](milestone-6.md).
* Many files of Tier B were left with exceptions by earlier parts, because they mix features. Each of those lists must be empty at the end.
* Small features that only these tests need, and that no earlier part builds: `UNLOGGED` tables and sequences, `pg_views`, `pg_sequences`, `pg_sequence_last_value`, `pg_sequence_parameters`, `pg_get_sequence_data`, `ALTER SCHEMA ... RENAME TO`, temporary tables, views and their schema in `pg_class` and the other tables of the catalog, `pg_table_size` and its relatives with the estimate of FoundationDB, PostgreSQL's own rows of `pg_description`, the notice about a name in a statement that is cut to 63 bytes, and finding by its bare name a type or function that somebody created in `pg_catalog` or moved there.
* The isolation specs of [groups 2 and 3](../audit/isolation-specs.md#group-2-judged-by-serial-orders) that need Phase 3 join, under the rules that hold for Tenax.

## To decide with the owner

* What to do about line 188 of `float8`. Several rows of a table without a key cause an error there, and because such rows are stored [in random order](../decisions/0010-rows-by-primary-key.md), it is not always the error that PostgreSQL reports first. Until then `testkit/given_up.toml` accepts both, but the file `float8` cannot pass reliably. An entry in the [ledger](../testing.md#the-ledger-testkitledgertoml) is one way.

## Exit criteria

* [ ] **100% of Tier A + Tier B** passes in order-aware mode (serially and in parallel) with frozen expected files and an empty or owner-approved ledger.
* [ ] The owner has looked again at every entry left in `testkit/given_up.toml`, such as those of `prepared_xacts`, and each reason still holds.
* [ ] Line 188 of `float8` is settled, and the file passes in every run.
* [ ] The rate on newly generated queries has not fallen during the climb.
* [ ] All isolation specs of groups 1 to 3 pass under the rules of [ADR-0060](../decisions/0060-judge-tenax-by-commit-order.md) and the owner's rule for group 3.
