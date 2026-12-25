# Milestone 3.2: Transactions through SQL

[Back to Milestone 3](milestone-3.md)

`tenax-txn` can do all of this since Milestone 2. This part connects it to sessions, and lets PostgreSQL judge the result.

* **The full transaction lifecycle:** `BEGIN`, `COMMIT`, `ROLLBACK`, savepoints, an error that ends the transaction, implicit transactions of several statements, and unknown commits ([transactions.md](../transactions.md)).
* **Portals** that stay open in a transaction read at the command number they [began with](../transactions.md#writes-and-savepoints).
* **[Automatic retry](../transactions.md#automatic-retry)** with all its rules, now that several statements can share a transaction.
* **[Renewal of snapshots](../transactions.md#renewing-the-snapshot)** for SQL sessions ([ADR-0061](../decisions/0061-renew-the-snapshot.md)). `transaction_timeout` and `idle_in_transaction_session_timeout`, which are only accepted before, now work.
* **Slow clients:** read results ahead, and pause without a thread ([ADR-0066](../decisions/0066-slow-clients-hold-memory-not-threads.md)).
* **Row locks** as conflict ranges, with `0A000` for `NOWAIT` and `SKIP LOCKED`, and the setting `tenax.skip_locked` ([ADR-0016](../decisions/0016-row-locks-conflict.md), [ADR-0046](../decisions/0046-skip-locked-opt-in.md)).
* **Replay on PostgreSQL:** [generated SQL](../testing.md#generated-sql) of several sessions runs again on PostgreSQL in the order of the commits ([ADR-0068](../decisions/0068-replay-sql-histories-on-postgresql.md)). It grows with every later feature.
* **[Isolation tests](../testing.md#isolation-tests):** teach `testkit` the stricter rule for Tenax ([ADR-0060](../decisions/0060-judge-tenax-by-commit-order.md)), and adapt the specs of [group 2](../audit/isolation-specs.md#group-2-judged-by-serial-orders) that need only features built by now. `isolationtester` needs the function `pg_isolation_test_session_is_blocked`.

## To decide with the owner

* What happens when a transaction that only reads has recorded too much. Until then it fails with `54000` at the [limit of 9,000,000 bytes](../transactions.md#limits-and-copy), which is about 100,000 rows with a 32-byte key, read one by one. The alternative is to merge recorded ranges, which needs less space but can cause needless `40001` errors.

## Exit criteria

* [ ] Generated SQL of several sessions, with savepoints and failing statements, agrees with its replay on PostgreSQL. The replay fails when a conflict range is left out on purpose.
* [ ] [Every order of two small transactions](../testing.md#simulation-generated-input-and-model-checking) runs again as SQL statements, and each result fits the order of the commits.
* [ ] Two transactions that `SELECT ... FOR UPDATE` the same row never both commit.
* [ ] Transactions that touch unrelated rows never conflict, for every kind of plan that exists by now.
* [ ] In tests, every `40001` from a conflict names the table or index that was hit, and the commit that wrote there ([isolation tests](../testing.md#isolation-tests)). The check fails when a statement records a range it did not need.
* [ ] On a real cluster, a transaction that stays open for 30 seconds commits when nobody changed what it read, and gets `40001` when somebody did. The simulation finds a wrong result when a transaction continues at the helper's own version, and when a row read during the helper is kept without a check.
* [ ] After the renewal of a writing transaction has failed, every statement that touches data fails with `40001`, and so does `COMMIT`, also after `ROLLBACK TO SAVEPOINT`. PostgreSQL 18 answers the same in the [scenario of ADR-0071](../decisions/0071-a-lost-snapshot-stays-lost.md).
* [ ] A result that fits into the buffer reaches a client that reads for longer than five seconds. A larger one arrives completely or ends with an error, also when it is fetched in portions.
* [ ] All 14 Hermitage scenarios pass on Tenax at every isolation level under the stricter rule, and so do the adapted specs of group 2. The specs of [group 1](../audit/isolation-specs.md#group-1-true-as-it-is) print PostgreSQL's text. Both as far as their features are built. The rule fails on a stale read and on a conflict without a reason, each built in on purpose.
* [ ] `SKIP LOCKED` is an error by default. With `tenax.skip_locked = for_update`, workers that take jobs from one queue under faults never both commit the same job, and every job is done in the end. Workers that took different jobs both commit.
* [ ] A batch of writes that hits a conflict applies completely or not at all, whether it is sent as one simple query or as a pipeline before one `Sync`. The test fails when automatic retry is allowed for the last statement alone.
* [ ] `INSERT ... RETURNING` on a hot row gets no `40001` while its answer fits into the buffer, and is never repeated after a byte has been sent ([ADR-0065](../decisions/0065-nothing-sent-means-no-byte-left.md)).
* [ ] JDBC with `autosave`, and nested transactions in psycopg and tokio-postgres, pass in the [driver programs](../../testkit/README.md#real-drivers).
