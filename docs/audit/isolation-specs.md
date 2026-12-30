# What PostgreSQL's isolation specs say about Tenax

Status: **approved by the owner** ([ADR-0060](../decisions/0060-judge-tenax-by-commit-order.md)). The specs are in no tier. Those of groups 1 and 2 count from the
milestone that builds what they need.

## Result

PostgreSQL 18.6 has 124 isolation specs with 3081 permutations: 122 in its schedule, and two that need prepared transactions.

| Group | Specs | Permutations | Of these, Phase 1 features are enough for |
|---|---|---|---|
| **1. True as it is.** Tenax must print the same text | 7 | 32 | 6 specs, 24 permutations |
| **2. Serial orders.** The story is about Tenax too, but PostgreSQL's text is not | 40 | 731 | 23 specs, 474 permutations |
| **3. Table changes** while other transactions run | 14 | 358 | 4 specs |
| **4. Nothing.** Only about waiting, deadlocks, physical storage or features Tenax will not have | 63 | 1960 | |

`prepared-transactions` alone has 1432 of the permutations in group 4.

## Why the text differs

PostgreSQL's expected files show what *its* locks do. [Tenax](../transactions.md) differs in four ways:

- It never waits for another transaction, so `<waiting ...>` never appears.
- A conflict shows up at `COMMIT`, not at the statement that causes it.
- Read Committed and Repeatable Read are strictly serializable. Where PostgreSQL shows an anomaly, as in `read-only-anomaly`, printing the same would be a bug.
- It sometimes aborts a transaction that PostgreSQL commits, because FoundationDB puts transactions in the order they commit.

## Group 1: true as it is

No step waits, and every error comes at a `COMMIT`.

| Spec | Permutations | What it shows |
|---|---|---|
| `simple-write-skew` | 6 | Two updates that each undo what the other relied on |
| `index-only-scan` | 6 | The same with `min()` over an index |
| `predicate-lock-hot-tuple` | 1 | The same with two rows |
| `fk-contention` | 3 | Adding a child does not conflict with a change to another column of the parent |
| `update-locked-tuple` | 6 | The same, with updates of the child |
| `inplace-inval` | 2 | The catalog cache after a `CREATE INDEX` that was rolled back |
| `matview-write-skew` (Phase 3) | 8 | Refreshing a materialized view against changes to its table |

This needs two things from Tenax:

- At Serializable, the error must read `could not serialize access due to read/write dependencies among transactions`.
- The two foreign key specs hold only if [ADR-0047](../decisions/0047-foreign-key-reference-key.md) is proven and used: foreign key checks conflict only with changes of the key.

## Group 2: judged by serial orders

The question is the one `testkit` already asks for Hermitage: [could the committed transactions have run one after the other?](../../testkit/README.md#the-serial-order-check)

| | Specs |
|---|---|
| **Phase 1 is enough**, and many permutations should match the text too | `receipt-report`, `temporal-range-integrity`, `project-manager`, `classroom-scheduling`, `total-cash`, `referential-integrity`, `partial-index`, `two-ids` |
| **Phase 1 is enough** | `read-only-anomaly`, `-2`, `-3`, `read-write-unique`, `-2`, `-4`, `multiple-row-versions`, `update-conflict-out`, `insert-conflict-do-nothing`, `-2`, `insert-conflict-do-update`, `-2`, `-3`, `propagate-lock-delete`, `serializable-parallel` |
| **Needs Phase 3** | `read-write-unique-3`, `ri-trigger`, `fk-partitioned-2`, `fk-snapshot`, `eval-plan-qual`, `eval-plan-qual-trigger`, `inherit-temp`, `insert-conflict-do-update-4`, `merge-insert-update`, `merge-delete`, `merge-update`, `merge-match-recheck`, `predicate-gin`, `partition-key-update-1`, `-2`, `-3`, `-4` |

- For the eight specs in the first row, a model predicts that Tenax prints PostgreSQL's text in 312 of 435 permutations. It was not run.
- The check cannot read these specs as they are. Their copies in `testkit/isolation/` have the form of the Hermitage scenarios, with a last step that reads the final rows, because most of them never show any. The vendored files stay unchanged. `testkit/tenax_isolation.toml` says what the specs without a copy wait for.
- `multiple-row-versions` inserts 1,000,000 rows in one statement, which is [too large for one transaction](tier-a-dependencies.md#tests-too-large-for-one-transaction). It needs a smaller copy.
- `eval-plan-qual` and `merge-update` also print plans or physical row addresses. Those permutations would be left out.

## Group 3: table changes

`alter-table-1`, `alter-table-2`, `sequence-ddl` and `drop-index-concurrently-1` need only Phase 1. `alter-table-3`, `alter-table-4`, `create-trigger`,
`ddl-dependency-locking`, `fk-partitioned-1`, `partition-concurrent-attach` and `detach-partition-concurrently-1` to `-4` need Phase 3.

PostgreSQL makes one side wait. Tenax aborts the transactions that used the old table ([ADR-0024](../decisions/0024-schema-changes-abort-only-users.md)): a
transaction that wrote and used an object which another committed schema change altered in the meantime must have failed with `40001`. The copies of
the four specs are in `testkit/isolation/`.

## Group 4: nothing about Tenax

| About | Specs |
|---|---|
| Deadlocks | `deadlock-simple`, `deadlock-hard`, `deadlock-soft`, `deadlock-soft-2`, `deadlock-parallel`, `fk-deadlock`, `fk-deadlock2` |
| Who waits for a row lock | `lock-update-delete`, `lock-update-traversal`, `lock-committed-update`, `lock-committed-keyupdate`, `delete-abort-savept`, `delete-abort-savept-2`, `aborted-keyrevoke`, `multixact-no-deadlock`, `multixact-no-forget`, `tuplelock-conflict`, `tuplelock-update`, `tuplelock-upgrade-no-deadlock`, `tuplelock-partition`, `insert-conflict-specconflict`, `merge-join` |
| `NOWAIT`, `SKIP LOCKED` and timeouts | `nowait`, `nowait-2` to `-5`, `skip-locked`, `skip-locked-2` to `-4`, `lock-nowait`, `timeouts` |
| `VACUUM` and old row versions | `index-only-bitmapscan`, `freeze-the-dead`, `horizons`, `vacuum-no-cleanup-lock`, `vacuum-concurrent-drop`, `vacuum-conflict`, `vacuum-skip-locked` |
| Rebuilding files | `reindex-concurrently`, `reindex-concurrently-toast`, `reindex-schema`, `multiple-cic`, `cluster-conflict`, `cluster-conflict-partition`, `plpgsql-toast` |
| Locks on tables, roles and catalog rows | `intra-grant-inplace`, `intra-grant-inplace-db`, `truncate-conflict`, `drop-owned-grant`, `partition-drop-index-locking`, `temp-schema-cleanup` |
| Hash and GiST indexes | `predicate-hash`, `predicate-gist` |
| Inside PostgreSQL's processes | `subxid-overflow`, `serializable-parallel-2`, `serializable-parallel-3` |
| Features outside the plan or after v1.0 | `async-notify`, `pub-concurrent-drop`, `stats`, `prepared-transactions`, `prepared-transactions-cic` |

A few of them would print the same text on Tenax, such as `serializable-parallel-2`. That would prove nothing, because what they test does not exist there.

## Decisions of the owner

1. **The four groups** are as listed above. A group 3 transaction that wrote and used an object which another committed schema change altered must
   have failed with `40001`.
2. **For Tenax, the order must be the one in which the transactions committed.** Any order is right for PostgreSQL, but it lets a stale read pass. `isolationtester` runs one
   step at a time, so the order is known. A transaction that only read takes its place at its first statement, where its view of the data begins.
3. **No needless conflicts:** for Tenax, a `40001` must follow a commit of another session that wrote after the failed transaction began.
4. **Each spec of group 2 is rewritten in the milestone that builds what it needs.** The first can run in Milestone 3; those with indexes, unique constraints, foreign
   keys or `ON CONFLICT` in Milestone 5.

## Limits of this audit

The groups come from reading the specs, their expected files and the design, not from running Tenax. Every spec of group 1 was checked permutation by permutation; the others were
sorted by what they do. A second, independent reading of the 122 scheduled specs came to the same 60 for "nothing about Tenax", except for `merge-join`, which it would judge by serial orders. It counted
`inplace-inval` as a table change.
