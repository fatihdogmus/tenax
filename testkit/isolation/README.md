# Adapted isolation specs

These are adapted copies of isolation test specs from PostgreSQL 18.6, under the PostgreSQL License (see COPYRIGHT), and of
`fk-relationship`, `check-constraint-locking` and `fk_triggers_use_latest_snapshot` from YugabyteDB
(commit `4a76dd6331da1e5fc2bcb563e4aefc50b549833d`, Copyright (c) YugabyteDB, Inc., Apache License 2.0, see `LICENSE`).
The first line of each spec describes its source.

## What was changed

- Each spec keeps its name and the comments that tell its story; setup and teardown SQL stays, each on one line.
- A session setup BEGIN becomes a named step: b1, b2, b3 or b4, or b_foo for a named session; plain BEGIN becomes BEGIN ISOLATION LEVEL READ COMMITTED.
- BEGIN ... READ ONLY DEFERRABLE becomes BEGIN ISOLATION LEVEL SERIALIZABLE, READ ONLY, DEFERRABLE, and BEGIN TRANSACTION forms become BEGIN ISOLATION LEVEL.
- Where the original has its own BEGIN steps, they keep their names and places and none are added.
- Steps keep their names and SQL on one line; ABORT becomes ROLLBACK, and SELECT * steps that can return several rows get an ORDER BY.
- multiple-row-versions uses 1000 rows, replaces row numbers 1000000 and 500000 by 1000 and 500, and its final reads non-null txt ordered by id.
- partial-index has 101 rows outside its index instead of 10001, and its final reads only the two ids that a step changes.
- insert-conflict-do-nothing-2 uses the simple ints table and moves show after COMMIT to final.
- insert-conflict-do-update-3 simplifies insert1; serializable-parallel puts SET debug_parallel_query in step s3set behind b3.
- alter-table-1 moves its second transaction to session s3 and adds b2 first in each permutation; both alter-table specs show the count of b for each a_id as its final, since 1000 rows are too many to print.
- sequence-ddl adds b1 first in each permutation, keeps its repeated permutation, and its final reads last_value and is_called of seq1.
- drop-index-concurrently-1 leaves out chkiso, explaini and explains, moves prepi and preps behind begin, forgets both statements in a teardown because the sessions go on to the next permutation, adds b2 first in its permutation, and its final shows the rows and count with data = 34 and whether test_dc_data exists.
- update-conflict-out writes each permutation on one line with its comments above.
- A session final shows all rows of all tables, ordered completely; several tables use one SELECT with a constant table column, UNION ALL, text casts, and ORDER BY column number.
- Permutations are written out explicitly with BEGIN steps first and final last.
- From YugabyteDB, `SET yb_transaction_priority_lower_bound`, `SET yb_transaction_priority_upper_bound` and `SET yb_max_query_layer_retries` are removed, and `PRIMARY KEY((product_id) HASH, date_added)` becomes `PRIMARY KEY (product_id, date_added)`.
- fk-relationship and check-constraint-locking keep the trailing reads as their final and read only their own table; check-constraint-locking drops the leading read before BEGIN and keeps the read inside the transaction for the repeatable-read and read-committed permutations.
- fk_triggers_use_latest_snapshot keeps all 37 permutations, including the 16 with SET CONSTRAINTS ALL DEFERRED. `BEGIN TRANSACTION ISOLATION LEVEL ...` becomes `BEGIN ISOLATION LEVEL ...`; where s1 also begins a transaction, it takes the same level as s2 (`s1_rc`, `s1_rr`, `s1_sr`), and in permutations without a BEGIN of s2 it is READ COMMITTED. The reads of pk_rel and fk_rel move to final, and the read inside s2 keeps an ORDER BY.
- A step that waits for a lock in PostgreSQL stays in place. PostgreSQL waits and then completes or fails; Tenax does not wait and reports `40001`, and the serial-order judge accepts a conflict with a reason.

## Files

- `specs/`: the adapted specs, and `lock-table.spec`, which is our own: PostgreSQL has no such spec.
- `expected/`: what PostgreSQL 18.6 prints for each spec, recorded from the oracle.
