# Transactions

How SQL transactions map to FoundationDB, what happens when a commit's outcome is unknown, and how sequences work. This covers `tenax-txn`.

Related: [foundationdb.md](foundationdb.md) for the limits, [storage.md](storage.md) for the key layout, [future/long-transactions.md](future/long-transactions.md) for lifting the 10 MB limit and waiting for locks.

**In short:** every SQL transaction is one FoundationDB transaction at a time, and only the last one writes. It reads from one point in time and keeps its writes in memory until `COMMIT`. Nothing waits for a lock, except for an [advisory lock](#advisory-locks): when two transactions get in each other's way, the first to commit wins, and the other gets error `40001`. A *conflict range* is how FoundationDB is told about this: a commit fails if a key in one of the transaction's read-conflict ranges was written, or covered by another transaction's write-conflict range, since the transaction took its view of the data.

* [Isolation and the view of the data](#isolation-and-the-view-of-the-data)
* [Renewing the snapshot](#renewing-the-snapshot)
* [Row locks](#row-locks)
* [Advisory locks](#advisory-locks)
* [Foreign keys](#foreign-keys)
* [Automatic retry](#automatic-retry)
* [Limits and `COPY`](#limits-and-copy)
* [Writes and savepoints](#writes-and-savepoints)
* [Unknown commits](#unknown-commits)
* [Sequences](#sequences)
* [Using `tenax-txn`](#using-tenax-txn)

## Isolation and the view of the data

Records: [ADR-0014](decisions/0014-one-foundationdb-transaction.md), [ADR-0015](decisions/0015-always-strictly-serializable.md), [ADR-0044](decisions/0044-view-at-first-statement.md)

Every SQL transaction maps to one FDB transaction at a time through v1.0. Only the last one writes. A transaction that outlives FDB's five seconds [renews its snapshot](#renewing-the-snapshot).

* All isolation levels execute with FDB's strict serializability. `SHOW transaction_isolation` reports the level the client asked for (default `read committed`), as PostgreSQL does.
* **The view of the data begins at the first statement, not at `BEGIN`,** as in PostgreSQL. `BEGIN`, `SET` and `SHOW` do not fetch the read version. Idle time after `BEGIN` therefore does not count towards the 5 seconds. In `tenax-txn` the first read, write or lock begins it. Under `REPEATABLE READ` and `SERIALIZABLE`, the server also begins it after a statement that reads nothing, such as `SELECT 1`, `PREPARE` or `DEALLOCATE`, if it stands in a block or beside other statements in one message. That costs one request, for the read version. Under `READ COMMITTED` such a statement does not begin it, so the next one sees what was committed in between. Both are as in PostgreSQL. `SET CONSTRAINTS` with names begins it too, because the names are looked up in the catalog of that view ([ADR-0054](decisions/0054-transaction-keeps-its-catalog.md)), while `SET CONSTRAINTS ALL` does not; PostgreSQL begins it with neither.
* Commit-time conflicts map to SQLSTATE `40001` (`serialization_failure`).
* Keep `tenax-txn` and `tenax-storage` capability interfaces cleanly decoupled from raw FDB handles, so that [long transactions](future/long-transactions.md) can be added after v1.0 without altering the binder, planner, or executor ([ADR-0040](decisions/0040-long-transactions-later.md)).

## Renewing the snapshot

Record: [ADR-0061](decisions/0061-renew-the-snapshot.md)

FDB keeps a version for five seconds. A transaction that lives longer proves that nothing it has read has changed, and continues at a newer version. `tenax-txn` *records* every key and range a transaction has read with a conflict range, including the [reference and children keys](#foreign-keys) and the [schema and name keys](catalog.md#which-transactions-a-schema-change-aborts). It does so for transactions that only read, too.

When the snapshot at version `R` is about 2.5 seconds old:

1. **Ask.** A helper FDB transaction sets its read version to `R`, adds everything recorded as read-conflict ranges, adds a write-conflict range on one fixed key that nobody ever reads (the [renewal key](storage.md#key-layout)), and commits. Without the write-conflict range FDB checks nothing and still reports success.
2. **Wait with new results.** While the helper runs, reads may go on, but their results are not handed to the executor yet. The helper may also cover ranges that are being read. The final commit is never sent while a helper runs, and no helper after the final commit.
3. **It committed at version `V`.** Nothing recorded has changed before `V`. The transaction continues in a new FDB transaction at read version **`V - 1`**, with the same conflict ranges. It is not `V`: FDB gives one version to a whole batch of commits, and a later one in the same batch may have changed something we read.
4. **Forget what the helper did not cover.** Results that were held back in step 2 and rows that were read ahead belong to `R`. They would hold at `V - 1` only if their range was in the helper. `tenax-txn` keeps none of them and always reads them again.
5. **It conflicted.** A transaction that has written or locked nothing may read on at `R` until that expires. Any other one is [lost](#a-lost-snapshot).
6. **The result is unknown, or takes too long.** Another helper starts from `R` again. A late helper does no harm, because it changes no data. Its late answer is ignored: an answer counts only for the helper it belongs to. A session that waits for a helper gives up after the helper's time limit of one second, and the helper then counts as unknown.

Rules that are easy to break:

* **A result is handed over and recorded in one step.** If a helper started between the two, it would not cover what the client has already seen. So a read that records something else than itself, as a [foreign key check](#foreign-keys) does, says so in the call that takes the result.
* **Renewals must not keep a read going forever.** Each one asks for all open reads again, so an overloaded FoundationDB can be overtaken every time. A wait that brings no result for ten seconds ends with `58030`, also if renewals succeed in between.
* The helper is never repeated by FDB's retry loop (`fdb_transaction_on_error`), which would take a new read version and forget the reads.
* It never writes the rows that were read, those of `FOR UPDATE`, or the transaction's [marker](#unknown-commits). Every later commit of the transaction would fail. Write-conflict ranges of `FOR UPDATE` belong to the final commit only.
* What was read **without** a conflict range is not covered by any helper:

| Read | After a renewal |
|---|---|
| `\xff/metadataVersion` | Read again at `V - 1`. If it moved, the transaction uses [the catalog of `V - 1`](catalog.md#the-catalog-and-its-cache) |
| The parent row of a [foreign key check](#foreign-keys) | Nothing: the reference key is recorded |
| The search for children of a [deleted parent](#foreign-keys) | Nothing: the children key and the children that were found are recorded |
| The epoch of a [sequence](#sequences) | Read again at the next `nextval()` |

* The [write buffer](#writes-and-savepoints), savepoints and `now()` do not change. The `epoch_bucket` of the marker is chosen at the final commit.
* One task finds the snapshots of a server that are due, and sends their helpers, eight at a time ([thread rule](foundationdb.md#the-client)). A transaction holds its results back only while its own helper is on its way. Its session then begins the new FDB transaction itself. Helpers do not wait in the [statement queue](foundationdb.md#overload), do not run with batch priority, and are spread over time.
* Neighbouring recorded ranges are merged, because every renewal sends all of them again.
* `transaction_timeout` and `idle_in_transaction_session_timeout` limit how long this goes on, [as in PostgreSQL](server.md#time-limits-of-a-session).
* After a recovery of FDB, every open transaction that has written or locked something is [lost](#a-lost-snapshot).

### A lost snapshot

Record: [ADR-0071](decisions/0071-a-lost-snapshot-stays-lost.md)

A transaction is *lost* when its snapshot is gone and could not be renewed. It can never commit, and `tenax-txn` marks it so until the whole transaction ends:

* Every request to read, write or lock data fails with `40001`, and so does `COMMIT`. Then nothing was written.
* A transaction that has written or locked nothing is lost only when it asks for data that its expired snapshot can no longer give. If it just commits, that succeeds: all it has read was true at one moment.
* `ROLLBACK TO SAVEPOINT` succeeds, and an `EXCEPTION` block can catch the error, as in PostgreSQL. Neither removes the mark, because the client has already seen the old data. A statement that touches no data still works.

## Row locks

Records: [ADR-0016](decisions/0016-row-locks-conflict.md), [ADR-0046](decisions/0046-skip-locked-opt-in.md)

Row-locking clauses conflict instead of waiting.

* `SELECT ... FOR UPDATE` / `FOR NO KEY UPDATE` adds a read *and* a write conflict range on each returned row's key, so two transactions locking the same row cannot both commit; the loser gets `40001`. `FOR SHARE` / `FOR KEY SHARE` adds only the read conflict range.
* A transaction that only locked rows with `FOR UPDATE` or `FOR NO KEY UPDATE` counts as a writing one, although it changed nothing: FoundationDB checks it for conflicts, and it writes its [marker](#unknown-commits). One that only used `FOR SHARE` or `FOR KEY SHARE` counts as reading, because it promises nothing after it ends.
* `NOWAIT` and `SKIP LOCKED` raise `0A000`, because silently ignoring them would break job queues.
* **`SKIP LOCKED` has an opt-in:** `SET tenax.skip_locked = for_update` treats the clause like plain `FOR UPDATE`. It does **not** skip: workers that ask for the next job at the same time get the same one, and all but one fail with `40001` at `COMMIT`. The data stays right, but more workers do not make a queue faster, and work outside the database may be done twice. The user documentation must say so. `NOWAIT` has no opt-in.
* Rows that a scan only read ahead, and that were not returned or passed over by `OFFSET`, never cause a conflict. Nor do rows kept for a half-read [portal or cursor](execution.md#executor) over a single scan of the table's own keys, unless they change before a renewal of the snapshot; other plans count all that they read.

### LOCK TABLE

A table lock is a set of conflict ranges on keys behind the table's [schema key](storage.md#key-layout), and `table_lock_rule` in `pkg/txn/table_lock.blood` says which mode touches which.

**What a client gets**

* Every mode answers at once.
* If `COMMIT` succeeds, nobody has committed a change since `LOCK TABLE` that the mode forbids.
* Whoever commits first wins. A transaction that does what another one's lock forbids, or that loses to such a commit, gets `40001` and has to be repeated.
* From `SHARE UPDATE EXCLUSIVE` up, a transaction that only locked and read is checked too, also a `READ ONLY` one. Its `COMMIT` can fail, and others can fail because of it: one that ran beside it, did what the mode forbids and commits after it.
* A view is locked itself, with every table and view in it, at every depth, in the same mode. A table is locked with its children, unless `ONLY` is written.

**What it does not get**

* **No turn.** Under steady writes, a transaction that locks in `SHARE` or a stronger mode can lose again and again, because every writer that commits first makes it fail. In PostgreSQL it waits once and then wins.
* **Nobody is kept out** while the transaction runs. Do not use what you read under the lock outside the database before `COMMIT` has succeeded. For work outside the database, such as sending a mail or letting only one worker run, take an [advisory lock](#advisory-locks), not `LOCK TABLE`.
* The modes below `SHARE UPDATE EXCLUSIVE` promise nothing to a transaction that changes nothing, because it is not checked at `COMMIT`.

**Differences from PostgreSQL**

* `LOCK TABLE` does not renew the [view of the data](#isolation-and-the-view-of-the-data). If the transaction has read before, it keeps that view: it does not see what others have committed since, and such a change counts like one made after the lock. As the first statement, `LOCK TABLE` begins the view.
* A transaction that only read the locked table, locked its rows with `FOR SHARE` or `FOR KEY SHARE`, or checked a foreign key against it can commit first without failing the lock's transaction, whatever the mode. In PostgreSQL `EXCLUSIVE` keeps out those row locks and checks, and `ACCESS EXCLUSIVE` the readers too.
* A transaction that only reads, and took no mode from `SHARE UPDATE EXCLUSIVE` up, never fails at its commit, also after an `ACCESS EXCLUSIVE` lock that ran beside it has committed. This and the point above both fit one order of the transactions.
* A `FOR UPDATE` or `FOR NO KEY UPDATE` that commits first makes a `SHARE` or stronger lock that ran beside it fail, also in the modes that do not conflict with it in PostgreSQL.
* After `ROLLBACK TO SAVEPOINT` the lock's conflict ranges stay, which can only cause a needless `40001`. A schema change that was rolled back disturbs nobody.
* `NOWAIT`, and a lock on a catalog table, raise `0A000`.

## Advisory locks

Records: [ADR-0074](decisions/0074-advisory-locks-lock.md), [ADR-0079](decisions/0079-advisory-locks-with-a-fence.md)

An advisory lock (`pg_advisory_lock(42)`) is a lock on a number that only the application understands. It is the only lock in Tenax that waits. It holds for all servers of the cluster, and is kept in FoundationDB. A model in [`testkit prove`](../testkit/README.md#proofs) comes before the code.

* **Each owner has a key of its own** under the lock, with the 16 random bytes of its server's [record](server.md#the-server-number) and its session. Taking and releasing a lock are small transactions of their own.
* **The fence:** while a session holds a lock, each of its writing transactions reads the owner's key in its final FoundationDB transaction, with a read-conflict range. If the key is missing, or gives less than the session believes to hold, the commit is refused before anything is written, and the session ends with `57P01`. Whoever removes the key makes all commits fail that the old owner still has under way. The conflict range alone is not enough: a transaction whose view begins after the loss finds no change since then, and would commit. After a conflict, a fenced commit reads the keys of its locks again, and answers `57P01` if one is missing or gives too little, otherwise `40001`. Transactions of sessions without such a lock do nothing extra.
* **The lock of a dead server** is removed by the next session that wants it, once the server has no record any more. After a crash that takes 30 to 45 seconds. After an ordinary stop the lock is free at once. What nobody asks for, the other servers remove a little later. A server that cannot trust its number any more, or finds its record gone or taken, ends its sessions that hold or wait for advisory locks. Normally it does so before others may take the locks.
* **If a lock cannot be given back,** because FoundationDB does not answer, the session ends with `57P01`, and its server goes on trying until the lock is free. A client that has just been told that its transaction is committed or rolled back hears this right after it, so it never takes a lock for free that is not. `pg_advisory_unlock` then fails and does not answer `true`.
* **Waiting:** sessions stand in line, and the first one is served first. One task per server watches for all of them, so a waiting session holds neither a thread nor a place among the running statements. If the news of a lock gets lost, the wait only lasts a few seconds longer, because the task looks at every wait again. A cancel request, `statement_timeout`, `lock_timeout` and a lost client end the wait.
* **Where a call can stand:** wherever `nextval()` can, and it is made [as often](execution.md#expressions-that-can-fail), as in PostgreSQL. So `SELECT id FROM jobs WHERE pg_try_advisory_lock(id) LIMIT 1` tries one job after the other and stops at the first free one. With an `ORDER BY` that needs a sort it tries all jobs first, also in PostgreSQL. Both kinds of call raise `0A000` in the `ON` of an outer join, when compared with a subquery (`IN`, `ANY`), in `ON CONFLICT`, and in the `LIMIT` of a query with row locks. A lock call also does in the argument of a function in the select list that returns rows.
* **Where a call can wait:** in a select list whose rows go to the client as soon as they are made, also [after a sort or `DISTINCT ON`](execution.md#expressions-that-can-fail). In a condition, in a subquery of an expression, or if something keeps or writes the rows after the call, such as a sort by its result, `DISTINCT`, a cursor, `INSERT`, `CREATE TABLE AS` or `COPY`, a call that would have to wait raises `0A000`, and one that gets its lock at once works. Rows from before the wait stay valid: no call is made twice.
* **`lock_timeout`** (`55P03`) limits only this wait, because nothing else waits for a lock. It counts for each wait anew. The client hears of the one that ended first, this or `statement_timeout`, and of `lock_timeout` if both ended at the same moment.
* **A circle** of sessions that wait for each other is found after `deadlock_timeout`. Exactly one of them fails, with `40P01`. A session waits for the owners and also for those who stand in front of it, so a circle can close through a place in the line.
* **The view of the data:** taking a lock does not itself begin it, but a query that calls one of these functions does, at every isolation level. If the transaction has a view when it gets the lock, its snapshot is [renewed](#renewing-the-snapshot) by a helper that is sent after the lock was granted, so that it sees what the last owner has committed. If something it has read has changed, the helper is refused, and the transaction is [lost](#a-lost-snapshot) and fails with `40001`, even if it has only read. The snapshot is renewed too after the session has given back one of two modes, because that changes the owner's key.
* **The fence protects only data in Tenax.** Work outside the database can be done twice if a server is cut off and the application does not notice.

## Foreign keys

Records: [ADR-0047](decisions/0047-foreign-key-reference-key.md), [ADR-0072](decisions/0072-children-key.md)

Foreign key checks conflict only with changes of the key. Rows are stored under one key each ([key layout](storage.md#key-layout)), so an ordinary read of the parent would make every new order fail when someone changes the customer's phone number. Instead:

* A check that finds the parent reads it without a conflict range, and adds a read-conflict range on the parent's [reference key](storage.md#key-layout), which means "this parent key exists". Nothing is ever stored there.
* Deleting a referenced parent, or changing its referenced columns, adds a write-conflict range on that reference key. Other updates of the parent abort nobody.
* A check that finds no parent uses ordinary reads with conflict ranges.
* Giving a child row a new foreign key value, by `INSERT` or `UPDATE`, or a new primary key, adds a write-conflict range on the [children key](storage.md#key-layout) of that parent, which means "the set of children of this parent". Nothing is ever stored there either.
* Deleting a parent, or changing its referenced columns, adds a read-conflict range on its children key, and searches for children **without** a conflict range. Each child that is found gets a read-conflict range on its row. So a new child, or a change to a child that was found, causes a conflict, and children of other parents do not, even without an index. An index only [makes the search shorter](execution.md#reading-by-a-key-or-an-index).
* A **deferred** check runs just before the commit, or at `SET CONSTRAINTS ... IMMEDIATE` ([deferrable foreign keys](choices.md#deferrable-foreign-keys-in-phase-1)). It is the same check, on the rows as they are then. Only the child's check and the parent's `NO ACTION` check can be deferred: `RESTRICT` and the other actions run with their statement. The list of checks still to do follows savepoints: what is rolled back is not checked, and a check that ran inside what is rolled back is to do again. A dropped constraint takes its checks with it. As in PostgreSQL, `TRUNCATE`, `DROP TABLE`, `CREATE INDEX` and `ALTER TABLE` (a rename apart) of a table with checks still to do fail with `55006`.
* **A foreign key that the transaction itself has added or enforced** is not yet in the catalog of other transactions, so their writes leave no reference key and no children key for it. For such a key, a check that finds the parent also puts a read-conflict range on the parent's row, a check of the rows that already exist puts one on all entries of the parent's index, and the search for the children of a removed parent puts one on all rows of the child table. Temporary tables need none.
* `ADD FOREIGN KEY` and `VALIDATE CONSTRAINT` check the rows that already exist, and read all reference keys of the parent's index with one range.
* Both keys hold the value as the parent's index encodes it, because the two columns may have different types, such as `int4` and `int8`.
* **The rules are one plain function,** `foreign_key_rule` in `pkg/txn/foreign_key.blood`. [`testkit prove`](../testkit/README.md#proofs) proves them for two and three transactions, also with renewals, deferred checks, savepoints, `SET DEFAULT`, a table that references itself and two foreign keys in one child, and fails if any one conflict range is missing, or if a transaction is refused although nothing it depends on has changed. One such refusal is allowed: when it meets only ranges that a failed or rolled back statement of the other transaction declared, because [those stay](#writes-and-savepoints). Not in the proof: combinations of deferred checks, `SET DEFAULT`, a table that references itself and two foreign keys with each other, savepoints without deferred checks except with `CASCADE`, more than two foreign keys, a child with a `NULL` in its key at the start unless its table references itself, keys that are added or enforced in the same transaction, and unknown commits.
* If the parent is found through a unique index that is not its primary key, the parent's "row" in these rules is the index entry, because that is what the check reads.
* PostgreSQL runs the checks and actions of a row's foreign keys in the order of their triggers. `ALTER CONSTRAINT ... ENFORCED` creates the trigger again, so a key that is enforced later comes last. Tenax checks them in the order in which the keys were created. Where one row breaks two keys, or two actions apply, the error reported first or the action run first can therefore differ, until [triggers](plan/milestone-12.2.md) bring PostgreSQL's order.

## Automatic retry

Records: [ADR-0045](decisions/0045-retry-only-whole-transactions.md), [ADR-0065](decisions/0065-nothing-sent-means-no-byte-left.md)

Tenax repeats a transaction by itself only if all of this is true:

* the transaction is implicit, and the failed statement is its **only** statement;
* no byte of its answer has left the server.

Statements that arrive together, in one simple query or before one `Sync`, share one implicit transaction. Repeating only the last of them would lose the writes of the others while the client is told that all succeeded, so the client gets `40001` instead. YugabyteDB had this bug in every version until 2024 ([advisory](https://docs.yugabyte.com/stable/releases/techadvisories/ta-21297/)).

The answer waits in a buffer (`tenax.retry_buffer`) while the statement may still be repeated. It is sent when the commit has succeeded, when the buffer is full, or when the client sends `Flush`. After that, a conflict is reported as `40001`. In the extended protocol only `Sync` shows that a statement was the only one, so the messages of the whole cycle are kept until then. An answer that cannot be repeated anyway, inside `BEGIN` or from a second statement, does not wait.

A repeat starts as if the first try had never happened:

* It takes a new read version, and `now()` is new too.
* Writes, `RETURNING` rows and notices of the failed try are dropped. Settings, prepared statements, temporary tables and catalog changes it made are undone.
* Sequence numbers it used stay used, so there may be gaps.
* The number of tries is limited, with deterministic jitter between them. After the last one the client gets `40001` once, and the session works on.

## Limits and `COPY`

Records: [ADR-0014](decisions/0014-one-foundationdb-transaction.md), [ADR-0019](decisions/0019-copy-all-or-nothing.md)

* A transaction may last longer than five seconds while nobody changes what it has read ([renewing](#renewing-the-snapshot)). Otherwise it fails with `40001`.
* **The limit is 9,000,000 bytes** ([storage.md](storage.md#key-and-row-encoding)), else `54000`. Writes, everything recorded as read, write-conflict ranges and the marker all count, as FoundationDB counts them. What was read costs about 90 bytes for a single row with a 32-byte key, also in a transaction that only reads. The limit is checked after every read, write and lock, and again at the commit, because a rollback can bring a larger old value back.
* **`COPY` is all-or-nothing by default**, inside or outside an explicit transaction. If it exceeds the 10 MB limit it fails, writes nothing, and its `HINT` names both opt-ins below.
* **Chunked `COPY` is opt-in**, per session with `SET tenax.copy_chunked = on` or per statement with `COPY t FROM STDIN WITH (CHUNKED true)`; the statement option wins. It loads in bounded FDB transactions (about 1 MB each). If it fails partway, earlier chunks stay, and the error reports how many rows were committed.
* **A chunked `COPY` waits a minute** for FoundationDB before it gives up, where every other statement waits [ten seconds](#renewing-the-snapshot), also to settle an [unknown commit](#unknown-commits). A load can fill the queue of a storage server, which then takes no writes until its disk has caught up, and a client cannot simply repeat a load of which some rows are committed. `statement_timeout` and a cancel still end it at once.
* Chunked `COPY` inside an explicit `BEGIN ... COMMIT` block is an error, never a silent break of atomicity.
* Phase 2 adds [online schema changes](catalog.md#online-schema-changes) and batched auto-commit DML execution modes for bulk maintenance.

## Writes and savepoints

Records: [ADR-0020](decisions/0020-write-buffer.md), [ADR-0062](decisions/0062-checks-see-the-latest-write.md)

All mutations wait inside the SQL node, in an ordered in-memory map. Each write carries the number of the command that made it.

* **Commands.** One counter per transaction. A statement of the client, a referential action (`CASCADE`, `SET NULL`) and each statement inside a function or trigger is a command of its own. All parts of one `WITH` share one number.
* **Queries** see what FoundationDB holds, together with the writes whose number is lower than their own. So `INSERT INTO t SELECT * FROM t` ends, and a failed statement leaves no partial writes. A portal or cursor keeps the number it began with. A `STABLE` function uses the number of its caller, a query in a `VOLATILE` function takes a new one.
* **A write whose portal is suspended is held.** It has stored all its rows at its first `Execute`, but PostgreSQL raises its counter only when a command ends. So commands that begin meanwhile see only what the held write saw. Their numbers still grow, so that a savepoint can tell the writes apart. `Parse`, `SAVEPOINT`, `RELEASE`, `Sync` and any other command that runs to its end show the held writes. Binding, describing or closing a portal and the empty query do not.
* **Checks** see the latest write, also one of their own command: unique keys, `ON CONFLICT`, and foreign keys. Unique keys are checked when the row is written, foreign keys after all rows of the command.
* **Changing a row** starts from its latest version. If the command itself or a held write wrote that version, the row is skipped, and `ON CONFLICT DO UPDATE` and `MERGE` fail with `21000`. If a later command wrote it, as a trigger can, the statement fails with `27000`.
* **A savepoint is a value of the counter.** `ROLLBACK TO SAVEPOINT` drops the writes with that number or a higher one, **but never read-conflict ranges:** the client has already seen those values and may act on them, so forgetting the reads would allow wrong results. Row locks and other write-conflict ranges stay too, which can only cause a needless `40001`.
* An older version of a key stays in the buffer as long as a running query, an open portal, a held write or a savepoint can need it, and no longer. The buffer lists it under the oldest of them, so that ending a command or releasing a savepoint looks only at what was kept for it. It counts for the [memory of the server](server.md#the-memory-of-statements), but not for the [limit of 9,000,000 bytes](#limits-and-copy), because it is never sent.
* **Whoever stops using a command number ends it,** also after an error and when a portal is dropped. Behind a savepoint the transaction lives on, so a number or a read left open would hold old versions until it ends.

## Unknown commits

Record: [ADR-0021](decisions/0021-commit-marker-and-fence.md)

After some errors nobody knows whether the commit happened: `commit_unknown_result`, `transaction_timed_out`, `cluster_version_changed`, and any commit cancelled after it was sent. So every read-write transaction leaves a *marker* that proves its commit. Finding no marker is not enough by itself: the original commit may still be in flight and land after the check, so a retry could apply the write twice. The resolver therefore **fences** the original.

1. Every read-write transaction generates a unique `(txn_id, epoch_bucket)`, writes `("sys", "m", shard_byte, epoch_bucket, txn_id) -> 0x01` (where `shard_byte` is the first byte of the random `txn_id`, spreading marker writes uniformly across all FDB shards), and adds a **read-conflict range on its own marker key**.
2. A background sweeper periodically range-clears expired `epoch_bucket` ranges older than retention window `R` (default 15 minutes) and **atomically** advances `("sys", "m_gc_watermark")` to the highest cleared bucket.
3. On an ambiguous outcome, the SQL node receives a `linear CommitUnknownToken` and must resolve it in a fresh **read-write** transaction reading `("sys", "m_gc_watermark")`, the marker key and the [format version](storage.md#changing-a-stored-format), the last one with a conflict range:
   * **If the format version is unknown or missing:** This server may no longer understand the marker, and must not write a fence. Fail closed with `08007`.
   * **Else if `txn_epoch <= gc_watermark`:** The marker may have been swept while this node was partitioned. **Fail closed:** report SQLSTATE `08007` (`transaction_resolution_unknown`) and close the client connection. Never assume uncommitted and never retry.
   * **Else if the marker is `0x01`:** The commit succeeded. Return `CommandComplete` to the client.
   * **Else if the marker is `0x00`:** An earlier attempt of this resolver already fenced the original. The commit did not and cannot happen.
   * **Else (marker absent):** Write `0x00` to the marker key and commit. Once that commits, the original can never commit, because its read conflict on the marker key now fails. Only then is it safe to repeat the transaction, if the rules of the [automatic retry](#automatic-retry) allow it, or to surface the error cleanly.
   * **If the resolver itself fails or is ambiguous:** Run it again (it is idempotent) until a bounded deadline, then fail closed with `08007` and close the connection.
4. `SimKvStore` must model ambiguous commits that land *late*, after the client has seen the error, and `tenax-fdb-wire` must not rely on `libfdb_c`'s internal in-flight check.

More about this:

* **A commit that surely did not happen** and may be repeated is sent again with the same marker at the same read version, for a limited time. A conflict is never sent again.
* **The resolver must run where it cannot be cancelled.** In a cancelled scope it can ask nothing, and answers `08007` at once.
* **The sweeper** clears all buckets up to the new watermark, not only those since the last one, so it also removes markers that a server with a slow clock wrote late. The watermark never goes back. It sweeps nothing if it does not know the format version.
* [`testkit prove`](../testkit/README.md#proofs) proves this protocol wherever the original commit lands, and finds a wrong answer if the fence, the watermark or the read conflict on the marker is missing.

**Compile-time safety.** Transaction handles (`linear struct ActiveTxn`) and ambiguous commit tokens (`linear struct CommitUnknownToken`) are `linear` types: forgetting to commit or abort a transaction, or to resolve an ambiguous commit, is a compile error (`linear_not_consumed`).

## Sequences

Record: [ADR-0022](decisions/0022-sequence-blocks.md)

* `nextval()` draws from a node-local pre-allocated range (e.g., 1,000 values) reserved via a short, separate FDB transaction so concurrent inserts never contend on a single counter key.
* **A sequence that the open transaction created or altered is served inside that transaction,** from its write buffer and without a block. A separate transaction could not see it, so `BEGIN; CREATE TABLE t (id serial, ...); INSERT INTO t ...` would fail. After a rollback the sequence is as it was before.
* **A write draws its numbers for a whole batch of rows.** If a row fails, the numbers drawn for the rows after it go back, and `currval()` and `lastval()` are those of the failing row, as in PostgreSQL. If another session of the same server used the sequence meanwhile, they stay a gap. A sequence with `CYCLE`, and a call behind `CASE` or `COALESCE`, is drawn row by row. So is a write whose `RETURNING` list, or the query that reads it in a `WITH`, could still fail at one of its rows. Plain columns in `RETURNING` cannot.
* `setval()`, `ALTER SEQUENCE` and `DROP SEQUENCE` atomically increment the sequence's `seq_epoch`. `setval()` commits at once in its own short transaction, so it survives a rollback, as in PostgreSQL. The node also drops its cached block, so the next `nextval()` continues from the new value even in the same transaction. `setval()` does **not** touch `\xff/metadataVersion` or any schema key, so it aborts no other transaction. `ALTER`/`DROP SEQUENCE` are DDL and also follow the [rules for schema changes](catalog.md#which-transactions-a-schema-change-aborts).
* The first `nextval()` on a sequence in each snapshot of a transaction, so also after a [renewal](#renewing-the-snapshot), reads the sequence key without a conflict range. If the epoch has advanced, the node discards its cached block before serving a value. Every transaction that starts after a `setval`/`RESTART` commits therefore sees it, on every SQL node, at the cost of one small read that can run in parallel with the statement's other reads.
* **`ALTER SEQUENCE` on a sequence that its own transaction has already used renews the snapshot first.** `setval()` and the reservation of a block commit on their own, after the snapshot. Without the renewal, `BEGIN; SELECT setval('s', 5); ALTER SEQUENCE s ...; COMMIT` would lose the `setval()` or fail with `40001` however often it is repeated.
* **If another session has dropped the sequence after the view of the transaction began, `nextval()` and `setval()` fail with `40001`,** like everything else that used a changed object. A statement outside a transaction block is then repeated, and says `42P01`. Whether the sequence was dropped is decided by [renewing the snapshot](#renewing-the-snapshot). If nothing that the transaction used has changed, the state is missing for no good reason, and the answer is `XX001`.
* **`ALTER SEQUENCE` takes back the numbers of this server's block that nobody got,** so it continues after, and compares its limits with, the last number that was given out here, as in PostgreSQL. With a `CACHE` above 1, PostgreSQL loses the numbers that the session still holds, and `last_value` counts them as used. Tenax does neither. Numbers that other servers hold stay lost. If the transaction does not commit, the server gets its unused numbers back. If the outcome of the commit is unknown, it does not, because they may have been given out again.

## Using `tenax-txn`

A server has one `Renewals`, and one task that runs `keep_renewing` on it. A statement gets the transaction [of its session](server.md#the-transaction-of-a-session), which is on that list. Every SQL transaction is an `ActiveTxn`. All of them need only the capabilities `KvStore`, `Clock`, `Random` and `Tasks`.

| To | Call |
|---|---|
| Begin and end | `ActiveTxn.begin`, `commit`, `roll_back`. The last two consume the handle |
| Keep it while no statement runs | `rest` ends its FoundationDB transaction and gives a `RestingTxn`, which is still renewed. `wake` gives the `ActiveTxn` back, `give_up` ends it |
| Run a command | `begin_command` gives its number, `end_command` says that nobody reads with that number any more |
| Hide a write from later commands, as for a suspended portal | `hold_writes`, called before the command writes, and `show_writes` |
| Ask whether a row was changed by a write that the command does not see | `is_changed_unseen` |
| Read a key | `start_get`, then `take_value`. Several reads can be on their way at once |
| Scan a range | `start_scan`, `next_rows` for each portion, `stop_read` at the end |
| Read what is recorded differently | `take_value_declaring` and `next_rows_declaring`: a function says which ranges to record for this result |
| Depend on what was looked up in a copy of an older version | `open_view`, `declare_reads_at` |
| Read and write rows of any size | `start_row`, `take_row`, `write_row`, `delete_row` |
| Write the versionstamp of the commit into a key | `stamp` |
| Clear a whole range, as for `TRUNCATE` or a dropped table. Reads see it, and later writes stay | `clear_range` |
| Lock | `lock`, `declare_read`, `declare_written` |
| Savepoints | `savepoint`, `rollback_to`, `release`. A `RestingTxn` has them too |
| Settle an unknown commit | `CommitUnknownToken.resolve`, with a time limit |
| Sweep old markers | `sweep_markers`. Every server calls it [regularly](server.md#tasks) |

* **A version for declared reads.** `declare_reads_at` takes the read version the caller's copy came from. A renewal between the lookup and the declaration checked nothing about those keys, so the call returns `false` and the caller must look again.
* **Sight.** Every read says what it sees of the transaction's own writes: `sight(command)` for a query, `.Latest` for a check.
* **Errors.** `Error.sqlstate` gives `40001`, `54000`, `57014` for a cancelled scope, `08007`, `58030` if the store fails, `XX000` for an unknown format version, and `XX001` for damaged data.
* **Settings.** `Settings` holds every time and size, so tests can [change them](testing.md#the-same-tests-under-other-settings).
