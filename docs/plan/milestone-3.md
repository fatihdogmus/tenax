# Milestone 3: Core SQL, Transactions, Algebraic PBT & `COPY`

[Back to the plan](README.md)

* Implement `tenax-binder` with PostgreSQL catalog-driven overload resolution and implicit coercions.
* Implement Phase 1 scalar types (`bool`, `int2`, `int4`, `int8`, `float4`, `float8`, `numeric`, `text`, `varchar`, `char(n)`, `name`, `bytea`, `date`, `time`, `timestamp`, `timestamptz`, `interval`, `uuid`, `oid`, `reg*`) and core Tier A built-in OIDs.
* Implement DDL (`CREATE`/`ALTER`/`DROP TABLE`, `SCHEMA`, `DATABASE`, `TEMP TABLE` per M0 audit, no-op `VACUUM`/`ANALYZE` if required by M0 audit) and DML (`INSERT`, `UPDATE`, `DELETE`, `SELECT`, `WHERE`, `ORDER BY`, `LIMIT`, `RETURNING`, `TRUNCATE`).
* Implement PK point lookups, PK range scans, and full table scans via closed-enum Volcano operators over `std.mem.Arena`. They read through the [read queue](../execution.md#the-read-queue), and memory is reserved from the server's [budget](../foundationdb.md#overload). The budget covers the parser too, whose memory [has no limit](../server.md#limits) before.
* Implement full transaction lifecycle (`BEGIN`/`COMMIT`/`ROLLBACK`, savepoints, error-aborts-transaction, implicit-statement auto-retry, `commit_unknown_result` resolution).
* Use the [renewal of snapshots](../transactions.md#renewing-the-snapshot) for SQL sessions ([ADR-0061](../decisions/0061-renew-the-snapshot.md)). `tenax-txn` has it since Milestone 2.
* Read results ahead of slow clients, and pause without a thread ([ADR-0066](../decisions/0066-slow-clients-hold-memory-not-threads.md)).
* Replay [generated SQL](../testing.md#generated-sql) of several sessions on PostgreSQL in the order of the commits ([ADR-0068](../decisions/0068-replay-sql-histories-on-postgresql.md)). It grows with every feature.
* Implement `COPY FROM`/`TO` (`STDIN`/`STDOUT` and server-side files) as specified in [transactions.md](../transactions.md#limits-and-copy): all-or-nothing by default, chunked only with `tenax.copy_chunked` or `CHUNKED true`.
* Implement row-locking clauses as conflict ranges, with `0A000` for `NOWAIT` and `SKIP LOCKED`, and the setting `tenax.skip_locked` ([ADR-0016](../decisions/0016-row-locks-conflict.md), [ADR-0046](../decisions/0046-skip-locked-opt-in.md)).
* Adopt YugabyteDB's `ddl_savepoint_toggle` as the first of the [borrowed scenarios](../testing.md#borrowed-scenarios).
* Teach `testkit` the stricter rule for Tenax in [isolation tests](../testing.md#isolation-tests) ([ADR-0060](../decisions/0060-judge-tenax-by-commit-order.md)), and adapt the specs of [group 2](../audit/isolation-specs.md#group-2-judged-by-serial-orders) that need only features built by now. `isolationtester` needs the function `pg_isolation_test_session_is_blocked`.
* Implement native Blood equivalents for the regression suite's C helper functions declared in `test_setup.sql`, resolved by symbol name.
* Join the audit with the scoreboard in `testkit`, so that every run also reports the [core statements](../testing.md#the-core-statements), per file and in total.
* Build the first four rules of [climbing with agents](../testing.md#climbing-with-agents) into `testkit` and CI: the ranked list of what to fix next, no statement goes backwards, nightly queries nobody has seen, and counting work instead of time.

## To decide with the owner

* What happens when a transaction that only reads has recorded too much. Until then it fails with `54000` at the [limit of 9,000,000 bytes](../transactions.md#limits-and-copy), which is about 100,000 rows with a 32-byte key, read one by one. The alternative is to merge recorded ranges, which needs less space but can cause needless `40001` errors.
* How advisory locks work, and what `LOCK TABLE` and `lock_timeout` do ([ADR-0074](../decisions/0074-advisory-locks-lock.md)).

## Exit criteria

* [ ] `test_setup.sql` runs cleanly against Tenax.
* [ ] The Tier A tests `boolean`, `int2`, `int4`, `int8`, `varchar` and `char` pass in order-aware mode.
* [ ] In `text`, `insert` and `select`, every core statement passes that needs only features built by now, except those that depend on an earlier Tier B statement. Each exception is listed with its reason.
* [ ] **Algebraic type PBT** passes for all Phase 1 types: reflexivity, symmetry, transitivity, and strict hash/equality coherence (`a = b ⇒ hash(a) == hash(b)`, including `1.0::numeric = 1.00::numeric`, `-0.0 = 0.0`, `char(n)` padding).
* [ ] **Wire text-vs-binary PBT** passes for all Phase 1 types against PostgreSQL 18.
* [ ] **`std.Tape`-shrunk differential expression fuzzing** against the PostgreSQL 18 oracle passes for the fixed CI seed budget.
* [ ] Generated expressions that mix untyped literals, numbers and text, in operators, comparisons, `IN` and set operations, give the same type, result or error as PostgreSQL 18. The first cases are examples E1 to E13 of [Ye and others, 2026](https://i.cs.hku.hk/~bruno/papers/toplas26.pdf), such as `'1.1' + 1`, which is an error, and `'1.1' + 1.1`, which is not. Set operations join in Milestone 5.
* [ ] CI fails on a change that breaks one passing statement while fixing others, and on one that adds needless trips to FoundationDB. Both are shown once with a deliberately bad change.
* [ ] The scoreboard shows what to fix next, and the nightly rate on newly generated queries.
* [ ] A statement that reads many rows waits in one task only, `LIMIT 1` starts only a few reads, and answers in any order give the same result ([ADR-0057](../decisions/0057-one-read-queue-per-statement.md)).
* [ ] `COPY` tests pass: a default `COPY` over 10 MB writes nothing and names both opt-ins; a chunked one loads fully; a chunked one that fails partway reports exactly the rows that were committed; chunked inside an explicit transaction is rejected.
* [ ] Two transactions that `SELECT ... FOR UPDATE` the same row never both commit.
* [ ] Transactions that touch unrelated rows never conflict, for every kind of plan that exists by now.
* [ ] In tests, every `40001` from a conflict names the table or index that was hit, and the commit that wrote there ([isolation tests](../testing.md#isolation-tests)). The check fails when a statement records a range it did not need.
* [ ] Constant expressions that fail give the same error or result as PostgreSQL 18, also in a branch of `CASE` that is never taken ([ADR-0073](../decisions/0073-the-planner-causes-no-errors.md)).
* [ ] On a real cluster, a transaction that stays open for 30 seconds commits when nobody changed what it read, and gets `40001` when somebody did. The simulation finds a wrong result when a transaction continues at the helper's own version, and when a row read during the helper is kept without a check.
* [ ] After the renewal of a writing transaction has failed, every statement that touches data fails with `40001`, and so does `COMMIT`, also after `ROLLBACK TO SAVEPOINT`. PostgreSQL 18 answers the same in the [scenario of ADR-0071](../decisions/0071-a-lost-snapshot-stays-lost.md).
* [ ] A result that fits into the buffer reaches a client that reads for longer than five seconds. A larger one arrives completely or ends with an error, also when it is fetched in portions.
* [ ] All 14 Hermitage scenarios pass on Tenax at every isolation level under the stricter rule, and so do the adapted specs of group 2. The specs of [group 1](../audit/isolation-specs.md#group-1-true-as-it-is) print PostgreSQL's text. Both as far as their features are built. The rule fails on a stale read and on a conflict without a reason, each built in on purpose.
* [ ] `SKIP LOCKED` is an error by default. With `tenax.skip_locked = for_update`, workers that take jobs from one queue under faults never both commit the same job, and every job is done in the end. Workers that took different jobs both commit.
* [ ] A batch of writes that hits a conflict applies completely or not at all, whether it is sent as one simple query or as a pipeline before one `Sync`. The test fails when automatic retry is allowed for the last statement alone.
* [ ] The Tier A files that pass also pass with the smallest internal sizes, and with every autocommit statement forced to retry once. A test covers each rule of the [automatic retry](../transactions.md#automatic-retry). A write with `RETURNING` is repeated while its answer fits into the buffer, and never after a byte has been sent.
