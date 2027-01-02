# The server

How the program `tenax` serves many clients with few tasks: who owns a connection, what each limit does, and how the server stops. The rules for the protocol itself are in [postgres-compatibility.md](postgres-compatibility.md). The reasons for the statement queue are in [ADR-0053](decisions/0053-bounded-statement-queue.md), and those for slow clients in [ADR-0066](decisions/0066-slow-clients-hold-memory-not-threads.md).

## Start

```
tenax serve --users FILE [--cluster-file FILE] [--fdb-library libfdb_c.so] [--listen 127.0.0.1:5432]
            [--login scram|trust] [--database NAME]... [--health-listen ADDRESS] [-c NAME=VALUE]...
tenax user NAME [--superuser] [--iterations 4096]
tenax locality [--cluster-file FILE] [--fdb-library libfdb_c.so] [--database NAME]
```

`tenax serve` needs a FoundationDB cluster and FoundationDB's client library ([how to get it](../pkg/fdb-ffi/README.md#the-library)). It opens its sockets at once, so that the health check answers. Then it does this, in this order:

1. It checks the [stored format](#an-unknown-stored-format) of the cluster. In an empty cluster it writes the format and what all databases share.
2. It takes its [server number](#the-server-number).
3. It creates each database of `--database` that is missing, and loads the catalog of each one.
4. It is *ready*: the health check answers 200, the log says `ready`, and clients are let in.

Several servers may start at the same time, also on an empty cluster. If the cluster does not answer, the server waits for it and does not end. It writes nothing before the first step has succeeded.

If two servers create the same database, one of them is first, and the other one uses that database. If a creator dies halfway, nobody sees [what it wrote](catalog.md), and another server that needs the database makes it at once.

Every value is checked once at the start. A bad one ends the program with exit code 1 and one line on standard error. A command line that cannot be read ends it with exit code 2. After a [shutdown](#shutdown), the exit code is 0 if it finished in time, and 1 otherwise. It is also 1 if the server ended because of an [unknown format](#an-unknown-stored-format).

### Options

| Option | Default | Meaning |
|---|---|---|
| `--users` | required | The file of users. |
| `--cluster-file` | see below | FoundationDB's cluster file. |
| `--fdb-library` | `libfdb_c.so` | FoundationDB's client library. A name without a `/` is searched for like any shared library. |
| `--listen` | `127.0.0.1:5432` | IP address and port for clients. Port 0 takes a free port. |
| `--login` | `scram` | What happens to a user whose line has no verifier. `trust` lets the user in. `scram` asks for a password and always refuses it. |
| `--database` | `postgres` | A database that the server creates at its start if it is missing. At most 63 bytes. It can be repeated. Clients can also name every other [database of the cluster](#databases). |
| `--health-listen` | none | IP address and port of the [health check](#health-check). |
| `-c` | | A setting. It can be repeated, and the last value wins. |

Without `--cluster-file`, the server takes the first of these, as FoundationDB's own tools do: the file that `FDB_CLUSTER_FILE` names, `fdb.cluster` in the current directory, `/etc/foundationdb/fdb.cluster`. It reads the file once and never writes to it. So if the coordinators of the cluster change, change the file before the next start.

A user with a verifier must always prove the password, also with `trust`. A user that is not in the file can never log in. With `scram`, such a user is asked for a password like everybody else, so nobody learns which names exist. With `trust` the answer is `role "..." does not exist`, as in PostgreSQL. `trust` is only for tests and closed networks.

### Settings

`-c` takes PostgreSQL's settings and the `tenax.*` settings, with PostgreSQL's units and rules for values. A `-` in a name counts as `_`.

* The settings of the [limits](#limits) set what the server does. A number without a unit is in the unit that PostgreSQL gives the setting. For `tenax.*` times this is milliseconds, and for `tenax.*` sizes it is kB.
* `scram_iterations` (default 4096) is the number of iterations of all verifiers.
* `server_version` sets the text that the server calls its version. The default is the version of PostgreSQL that Tenax follows.
* Every other setting is only a default for each session.

`SHOW` answers all of them. A session cannot change a `tenax.*` setting of the server: `SET` refuses it with `55P02`, as for any setting that takes effect only when the server starts.

The server refuses to start in these cases:

* `tenax.result_buffer` is under 64 kB, `tenax.receive_memory` is under 16 kB, or `tenax.statement_memory` is under 128 kB.
* `tenax.max_running_statements` is more than Blood can run at a time on this machine. Some tasks are kept for the server itself and for `COMMIT` and `ROLLBACK`.
* The process may not open enough files for `max_connections`, `tenax.max_unfinished_logins`, the health check, FoundationDB and a few more.
* The cluster file cannot be read, or the client library cannot be loaded.
* The threads that run statements have a stack under 32 MiB. The message is `cannot serve: the threads that run statements have a stack of 8 MiB and need 32 MiB`.
* There are no [time zones](#time-zones).

Each thread that runs statements reserves 64 MiB of address space for its stack, but only the pages it has used are memory. After a statement that needed much more than 1 MiB, the thread gives back all but 1 MiB. A limit on the address space (`ulimit -v`) and the commit limit of `vm.overcommit_memory = 2` count the whole 64 MiB of every thread. It is best to set no limit on the address space: with one that is too small, the server can stay in `the database system is starting up` without another message, or end when many sessions run statements.

### Time zones

The rules of all time zones come from the folder `/usr/share/zoneinfo` of the machine on which the server runs, and Tenax [has no table of its own](choices.md#a-chiselled-image). If the folder is missing or empty, the server refuses to start and names the package that fills it, `tzdata`.

* **A changed table needs a restart.** The server lists the files at its start, reads each one when a zone is first used, and then keeps it. So after an update of `tzdata`, restart all servers. Until then, two servers can know different rules.
* **A container has its own table** and does not see the one of its host. An update of the host changes nothing in the container: it needs a newer image.
* **A name never leads out of the folder.** The server knows only the names it has listed. A link counts only if it leads to a file inside the folder.
* **A damaged file** counts as a zone that does not exist, as in PostgreSQL.

### The file of users

One user per line, in the format of PgBouncer's `userlist.txt`, plus one word:

```
"app" "SCRAM-SHA-256$4096:<salt>$<StoredKey>:<ServerKey>"
"postgres" "" superuser
```

* The first text is the name, at most 63 bytes. The second is a SCRAM-SHA-256 verifier, or empty.
* `""` inside quotes is one quote.
* Empty lines and lines that start with `;` or `#` are skipped.
* Passwords in plain text are not accepted.
* Each name appears once, and there is at least one user.
* Every verifier has as many iterations as `scram_iterations` says, and a salt of 16 bytes. The server makes up verifiers with these numbers for users that are not in the file. Other numbers would show which users exist.

The made up salts come from all verifiers of the file, so servers with the same file make up the same ones. A file without any verifier gives each server its own.

### `tenax user`

It reads one line from standard input as the password, in UTF-8 and at most 1024 bytes, and prints one line for the file. At a terminal it asks for the password and does not show what is typed. Characters outside ASCII are normalized as in PostgreSQL ([SASLprep](postgres-compatibility.md#the-login)).

### `tenax locality`

It reads the cluster without writing anything, never starts an empty cluster and never joins a database. It prints:

* The count of storage servers, the redundancy mode and the total number of shards.
* Each storage server with its stored bytes, read rate and write rate.
* For every usable database, or for the one named by `--database`, each user table and each non-primary index, with its estimated size, the number of shards that touch its key span and the number of distinct storage servers that hold those shards. A table's own line stands for its rows in primary key order, so primary keys have no separate line. Views, sequences and temporary tables are not listed.
* The ten hottest shards with a write rate above zero, ordered by bytes written per second (ties in key order), showing the first key in words, up to three listed objects held in the shard and the storage servers holding it. With `--database`, only shards that touch that database are considered.

Sizes are FoundationDB's estimates, not exact byte counts. Heat is measured by bytes written because FoundationDB reports no per-shard read rate; the per-server table shows both reads and writes. Small tables share a shard with their neighbours in key order, which is why no write rate is shown on a table's line: a shard's writes belong to everything inside it. An unknown or unusable `--database` ends with exit code 1.

## Tasks

The number of tasks is fixed when the server starts. It never grows with the number of clients.

| Task | How many | What it does |
|---|---|---|
| **Watching task** | 1 | Owns every socket, connection, queue and counter. Accepts, reads, sends what a statement task could not send, logs clients in, decides who may run, keeps all deadlines. It never waits for a client, never parses SQL and never runs a statement. |
| **Statement task** | `tenax.max_running_statements` + 4 | Takes one connection, runs its work, sends the answer, and gives the connection back. The 4 extra tasks exist so that a `COMMIT` or `ROLLBACK` always finds a free one. The task that became free last gets the next work, because its memory is still in the processor's caches. |
| **Log task** | 1 | Writes log lines to standard error. |
| **Memory task** | 1 | Gives free memory back to the operating system ([when](#the-memory-of-statements)). |
| **Number task** | 1 | Takes, keeps and gives up the [server number](#the-server-number), and reads this server's [mailbox](#cancel-requests). |
| **Passing-on task** | 1 | Writes cancel requests for other servers into their mailboxes. |
| **Housekeeping task** | 1 | Removes dead servers, and once a minute the old [markers](transactions.md#unknown-commits). When a server has gone, it also removes what is left of its [advisory locks](transactions.md#advisory-locks), page by page and at a random moment within the next minute. |
| **Lock task** | 1 | Watches for all sessions that wait for an [advisory lock](transactions.md#advisory-locks), searches for circles, and repeats what failed when a session gave a lock back. It sleeps while there is nothing of this kind. |
| **Catalog task** | 1 | Checks or writes the stored format at the start, creates and opens the databases of `--database`, and later looks up [databases](#databases) that a client names. |
| **Snapshot task** | 1, and up to 8 helpers for a moment | [Renews the snapshots](transactions.md#renewing-the-snapshot) of all transactions that stay open for long, also while their client is idle. |

Only the last six wait for FoundationDB on behalf of the server. All but the snapshot task tell the watching task what happened and wake it, as a statement task does. The watching task itself never waits for FoundationDB.

**A statement task sends its own answer,** because the watching task would otherwise limit the whole server. It may do so only if nothing older waits for that client, and it never waits for the socket. What the socket does not take at once goes back with the connection, and the watching task sends it. The socket of a connection that is away is never closed, because its number could then belong to somebody else.

One task owns all state, so there are no locks and no races on it. A `Connection` *moves* to a statement task and moves back when the work is done. While it is away, the watching task remembers what happened to it: cancelled, lost, or shutting down. It applies that when the connection returns: first the loss, then the shutdown, then the cancel. A cancel belongs to the request that ran when it came. If a part of that request is already committed, as in `COMMIT; SELECT ...`, it ends the statement behind it. If the answer to the request is complete, the cancel is dropped, so it never hits the next one.

A statement that waits for FoundationDB does not wait until then. The watching task also notes the interruption in a small table, `storage.Interrupts`, which has one entry for each connection that is away. The waits of the statement task [look into it](foundationdb.md#the-capability-kvstore) and end within about 50 ms. The table is locked only for a look, never during a wait.

A statement that computes looks into the same table, also while the planner computes constants. It counts its work (`types.Effort`) and looks only after a certain amount, between two function calls and inside the long loops of `numeric`. The packages below the server know only the service `types.StopSign`. A function whose work can grow faster than its input must count it there. A single call that only passes over its text once does not look before it ends.

* A cancel request ends the statement with `57014`. It counts as done with that, so it is not applied again when the connection returns.
* After a lost client, or at the end of the shutdown time, nobody waits for the answer. The statement task drops it and gives the connection back as if the work had not begun. The session then ends as usual: `08006` in the log, or `57P01` for the client, without a `57014` before it.
* An entry belongs to one job and is gone when the job is done. So an interruption that comes too late finds nothing, and never hits the next statement or another client.
* `COMMIT` and `ROLLBACK` are never interrupted.

The watching task also keeps the [time limits of a session](#time-limits-of-a-session). A connection has at most one entry in its list of deadlines, so an idle client costs no work. While a statement is with its task, the task looks at the deadline before each piece of work, and every wait for FoundationDB ends at it. If a cancel and a timeout both happen during a wait, the error names the first one. A `Connection` has no clock. Its caller tells it the time (`tell_time`), and that the client has taken everything and is silent (`begin_silence`). It answers with the deadline for its work (`work_deadline`) or for the silence (`silence_deadline`).

A socket event names its client by a number that is never used twice. An event that was reported before its client left therefore finds nobody. The session number of a client that left is free again only at the end of the turn.

A statement task keeps a connection as long as one answer continues, but at most about 10 milliseconds beyond the statement that is running, and only until the answer has reached `tenax.result_buffer`. Then it gives the connection back. It never goes on with the next request, and a task that ends a transaction without a place never goes on with the statement behind it.

The watching task does check passwords. A SCRAM check on the server costs only three short hashes, because the slow repeated hashing happens in the client and when a verifier is made.

## The server number

Every server of a cluster has a number from 1 to 2047. It is part of every process number, so that a [cancel request](#cancel-requests) finds its server. Nobody configures it: the number task takes one.

* **A number belongs to whoever has its record.** The [record](storage.md#key-layout) holds 16 random bytes, drawn at each start of a server, and a counter. It holds no time, so servers never compare their clocks.
* **One transaction does everything.** It reads the record, and writes it with a higher counter if it is absent or our own. It takes a number, renews it and takes it back. At the start the server picks a free number at random.
* **A server renews every 5 seconds, and trusts its number for 20 seconds.** The 20 seconds count on its own clock, from before the transaction began, and only after a commit that surely succeeded. So a server that was paused or cut off knows by itself that its time is over.
* **Any server removes a dead one.** It looks at all records every 10 seconds. If a record has not changed for 30 seconds on the observer's own clock, it removes the record and the mailbox, but only if the record is still the same in that transaction. Between the 20 and the 30 seconds nobody has the number.
* **After an outage of the cluster nobody looks dead.** An observer that could not look for more than 15 seconds forgets what it saw and starts again.
* **If the end of a commit is unknown,** the server claims the same number again. That transaction reads the record, so an earlier one that is still on its way either is seen or can no longer commit.

What a server does when it has no number that it can trust:

| Situation | New clients | Open sessions | Health check |
|---|---|---|---|
| It is not ready yet | `57P03 the database system is starting up` | there are none | 503, or 404 after a signal |
| Its 20 seconds are over | `57P03 the database system is not accepting connections` | go on | 200 |
| Its record is gone, and nobody took the number | nothing changes: it takes the number back | go on | 200 |
| Another server has its number | get process numbers with a new number | go on with their old process numbers | 200 |

In the last three cases, sessions that hold or wait for an [advisory lock](transactions.md#advisory-locks) do not go on. They end with `57P01`, because others may take their locks. A statement that is running in such a session is ended first, but not a `COMMIT` or `ROLLBACK`: its answer still goes out.

If another server has the number, a cancel for an old session still works if it arrives at the server of the session. If it arrives at another one, it reaches nobody, because the secret does not match at the new owner of the number.

All these times follow a clock that stands still while the computer sleeps. A virtual machine that is suspended and wakes up can so trust its number for a few seconds although it has a new owner. Its first renewal ends that. Until then, a cancel for a session that it opens then can get lost, but never hits another session, because the secrets differ.

## Databases

The databases of the cluster are the rows of `pg_database`. The server keeps the open ones in memory and chooses a login's database there. If the server does not know the name, or nobody on this server number is in that database yet, the login waits while the catalog task looks it up or writes the session key. A client may name any usable database, also one that another server created a moment ago. This happens only after the user and the password are checked, so a stranger cannot find out which databases exist.

| What the look-up or enter finds | The client gets |
|---|---|
| A usable database | its session, and the database stays open |
| No such database | `3D000 database "..." does not exist` |
| A database with `datconnlimit` -2, which PostgreSQL gives to one that is half dropped | `55000 cannot connect to invalid database "..."` |
| No answer from FoundationDB in a few seconds | `58030 could not look up database "..." in FoundationDB` |
| 256 look-ups wait already | `53300 sorry, too many clients already` |

Only what was found is remembered. A name that was missing is looked up again the next time. Each login has a request of its own, so a client that goes away does not disturb another one that waits for the same database.

## An unknown stored format

A server never reads or writes a [stored format](storage.md#changing-a-stored-format) that it does not know. While it runs, a format that is missing or damaged counts as unknown too, and the log then calls the version found 0.

* **At the start** a cluster without a format counts as empty. If the format is unknown, the server stays up, but is never ready, and writes nothing. The log says which version was found and which one the server knows, again about every 10 seconds. The server goes on by itself when the format becomes one that it knows.
* **While it runs,** every transaction in which the server writes for itself also reads the format, with a conflict range. So once the format is raised, nothing that such a transaction writes can land. The first task that sees the new version tells the watching task, and the server ends:
  * It logs both versions and then [shuts down](#shutdown) at once, without the time to leave, also if it was leaving already. It lets no new client in, the health check answers 404, and sessions end with `57P01`: idle ones at once, others after the answer to their current request, or when `tenax.shutdown_timeout` is over.
  * It writes nothing more, not even to give up its number. Another server removes the number later.
  * The exit code is 1.

An idle server sees a raised format with its next renewal, so after about 5 seconds. To upgrade a cluster, replace all servers first and raise the format afterwards.

## Life of a connection

1. **Accepted.** At most 64 connections are accepted in one turn, so a flood of them does not delay the others. If the process has no free file descriptors, the server stops accepting for a moment.
2. **Logging in.** Counts as an unfinished login until the login is complete or refused. `authentication_timeout` limits the whole time, also the wait for a [database](#databases) that the server does not know yet.
3. **Idle.** Only data: the connection and its socket. No task and no buffer.
4. **Waiting.** It has something to run and stands in the queue. It costs no task.
5. **Running.** It is with a statement task.
6. **Sleeping.** `pg_sleep` keeps its place in the limit of running statements, but no task.
7. **Sending.** The statement task sends what the socket takes at once. The rest stays in memory, and the watching task sends it when the socket takes more. A buffer doubles when it grows, so the statement task copies a large answer into one that fits before it hands it over. With 1,000 slow clients the unused room would cost more than 1 GB.
8. **Paused.** The answer has reached `tenax.result_buffer`, and the statement has more rows. It has no place and no task, and its transaction [rests](#the-transaction-of-a-session). When the client has taken half of the buffer, the statement goes on like one inside an open transaction. Everything that ends a sleeping statement ends a paused one, and its `statement_timeout` goes on.
9. **Waiting for an [advisory lock](transactions.md#advisory-locks).** Like a paused statement it has no place and no task, and its transaction rests. When its wait ends with the lock, a loss or a deadlock, it goes into the queue like a statement inside an open transaction. If the queue refuses it, the session gives the lock back. During a [shutdown](#shutdown) it counts as a running statement.

While a connection waits, also for its database or a lock, runs, sleeps or is paused, the server still notices when its client goes away. A client that closes its sending side counts as gone, also if it could still read.

## The transaction of a session

All statements between `BEGIN` and `COMMIT`, of one simple query, or before one `Sync` share one transaction and one view of the catalog.

* **A statement borrows both** with `Backend.borrow_transaction`, and gives them back with `return_transaction`. The first one that asks begins them. **A statement never commits.** The session does, with work of its own at `COMMIT` or at the end of an implicit transaction, and this work is never interrupted.
* **Between two statements the transaction rests.** It then has no transaction open in FoundationDB. What stays is data: its version, what it has read and what it has written. The snapshot task goes on renewing it. So a client that is idle inside a block costs no place, no task and no FoundationDB transaction, only memory.
* **It is kept in a table of the server,** `OpenTransactions`, and the connection knows only its place there. A failed statement without a savepoint, `ROLLBACK` and every end of the session give it up at once, without a call to FoundationDB.
* **With a savepoint, an error gives nothing up.** It undoes at once what was written, set and changed in the catalog behind the innermost savepoint. `ROLLBACK TO` then goes on from there or from an older savepoint.
* **`SAVEPOINT`, `ROLLBACK TO` and `RELEASE` start no work.** The session answers them itself on the watching task, so they need no place, begin no transaction in FoundationDB and have no `statement_timeout`. They must therefore stay cheap however many savepoints, portals and settings a session has. An undo passes over all keys that the transaction has written, but only if something was written since the savepoint.
* **An unknown end of the commit** is [settled](transactions.md#unknown-commits) before the client gets an answer. If that fails, the client gets `08007` and the connection is closed.

## The statement queue

* A connection has a *place* from the moment its statement starts until the answer is complete, the client has to send something, or the client is too slow to take the answer. At most `tenax.max_running_statements` places exist.
* At most `tenax.max_waiting_statements` wait for a place, each at most `tenax.queue_timeout`. When the queue is full or the time is over, the statement fails at once with SQLSTATE `53000`. The default time is longer than FoundationDB's usual recovery.
* A statement that is repeated after a conflict goes into the queue again, with a new `tenax.queue_timeout`. Waits for FoundationDB begin after the queue and have limits of their own. Only `statement_timeout` limits all of it together, except the commit.
* A statement inside an open transaction goes before every new one, because others may wait for what its transaction holds. If the queue is full, it takes the position of the newest waiting statement that is not in a transaction, and that one fails.
* `COMMIT` and `ROLLBACK` need no place. They never wait in the queue and are never refused.
* A place that is given back goes straight to the first one that waits, so a free place means that nobody waits.
* A cancel request and a lost client end a waiting statement at once. So does a shutdown, unless the statement is inside an open transaction.

## Limits

| Setting | Default | What happens at the limit |
|---|---|---|
| `max_connections` | 1000 | Further clients get `53300 sorry, too many clients already` after they have named their user. Cancel requests still work. |
| `tenax.max_unfinished_logins` | 200 | Further clients that want to log in get `53300`. |
| `authentication_timeout` | 60 s | The connection is closed. |
| `tenax.max_running_statements` | 64 | Statements wait. |
| `tenax.max_waiting_statements` | 1000 | `53000` |
| `tenax.queue_timeout` | 10 s | `53000` |
| `statement_timeout` | 0 (none) | The statement fails with `57014`. Each session can set it, like the next four. |
| `lock_timeout` | 0 (none) | A statement that waits for an advisory lock fails with `55P03`. |
| `transaction_timeout` | 0 (none) | The session ends with `25P04`, and its transaction is rolled back. |
| `idle_in_transaction_session_timeout` | 0 (none) | The same with `25P03`. |
| `idle_session_timeout` | 0 (none) | The session ends with `57P05`. |
| `tenax.result_buffer` | 16 MiB | The statement [pauses](foundationdb.md#slow-clients) until the client has taken enough of its answer. `COPY TO STDOUT` pauses too. A single row or the rows of `RETURNING` that are larger fail with `53200`. What an operator keeps counts against `tenax.statement_memory`. |
| `tenax.client_write_timeout` | 30 s | A client that takes no byte for this long is disconnected. |
| `tenax.receive_memory` | 256 MiB | A message larger than 16 KiB that does not fit any more is thrown away while it arrives, and its statement fails with `53200`. |
| `tenax.send_memory` | 1 GiB | The client that has gone longest without taking a byte is disconnected. |
| `tenax.statement_memory` | 2 GiB | The statement that asks for more fails with `53200`. One client gets at most half of it. [What counts](#the-memory-of-statements) |
| `tenax.shutdown_timeout` | 5 s | What still runs is cancelled. |
| `tenax.leave_time` | 3 s | The [shutdown](#shutdown) begins. Until then the server is leaving. 0 means no time to leave. |
| `tcp_keepalives_idle`, `tcp_keepalives_interval`, `tcp_keepalives_count`, `tcp_user_timeout` | 0 | 0 means the value of the operating system. |

Messages have limits that are not settings:

* A message of more than 64 MiB is thrown away like one that finds no memory, and its statement fails with `53200`.
* The server reads at most 8 KiB from a client in one turn. Only a message that has its memory is read faster, 64 KiB at a time.
* The watching task reads messages, so a large one must not hold up the other clients: each pass over 64 MiB takes 8 to 13 ms. The text of a `Query` or `Parse` is therefore checked and put together while it arrives, and a value that fills more than half of the read buffer takes the buffer over instead of being copied. Freeing a lot of memory in one piece stops every thread that needs memory, about 0.1 ms per MiB, also when a statement task does it. What large operators do to other clients is under [the memory of statements](#the-memory-of-statements).
* A client that has begun a message larger than 16 KiB must send something every 60 seconds. If it does not, it is disconnected without a word, because the memory for the message is kept for it.

A refusal happens only after the start-up packet is read, because only then does the server know whether it is a cancel request. So the server also holds the sockets of clients that it will refuse, at most `tenax.max_unfinished_logins` of them. When one more arrives, it closes the one that came first, without a word. This way clients that connect and stay silent cannot keep a cancel request out.

### Time limits of a session

All clocks follow PostgreSQL's. That of `statement_timeout`:

* Each statement of a simple query has its own time. It starts with the value that holds at that moment, so a `SET` earlier in the same string counts. The time to parse the string belongs to the first statement.
* In the extended protocol it starts with the first `Parse`, `Bind`, `Describe` or `Execute`, and stops when an `Execute` has returned its last row, and at `Sync`. It goes on while the client is silent. If it runs out then, the error comes with the next message, and that message is not done.
* A function call has a time too.
* The time in the queue counts. `COMMIT` and `ROLLBACK` have no limit.

That of `transaction_timeout`:

* It starts with the first work of a transaction, also with a `Parse`, and again after `COMMIT` and `ROLLBACK` with `AND CHAIN`. It goes on while statements wait, run or sleep, and while the client is silent or slow to take its answer.
* It stops when the commit begins, so a commit that was sent is never reported as timed out. It also stops at every error: a failed block has only the idle limit, and `ROLLBACK TO` does not start it again.
* A `SET` inside the transaction starts it if none runs, and stops it with 0. Any other new value counts from the next transaction on. `ROLLBACK TO` brings the old value back, but neither starts nor stops the clock. A clock that runs out while the value is 0 ends nothing.
* If `ROLLBACK TO` brings back a 0, the clock even outlives its transaction, until one with a limit begins or an error stops it. If the value is above 0 when it runs out, the session ends, also outside a transaction. `COMMIT` stops the clock if the value is above 0, and `ROLLBACK` if the value before the first savepoint was.

Those of the two idle limits:

* They start when the client has taken its whole answer, and stop when its next message is complete. A pipeline without `Sync` is not idle.
* A failed block counts as idle in a transaction.

A cancel request and the time limits also end a statement while it is bound and planned. Only the parsing of its text runs to its end.

`statement_timeout` and `idle_in_transaction_session_timeout` count only if they are shorter than `transaction_timeout` or if that is 0.

A session that ends this way gives up its transaction, its place and its position in the queue at once. Only its last rows and the error still wait for a slow client, for a limited time.

### The memory of statements

All statements of the server share one budget, `tenax.statement_memory`. A statement that finds no room in it fails with `53200 out of memory` and a `DETAIL`, and everybody else goes on.

| What counts | How much |
|---|---|
| Parsing a text | An upper bound, reserved before the parser sees the text. It follows the number of words and signs, not the length: a list like `a,a,a,...` counts about 400 times its text, a long constant only a few times. |
| A JSON text or an array when it is checked, built or written | For `json` its text. For `jsonb` the stored value while it grows, which is about its text, or three times that when the first room was too small. If an object has a key twice or its keys not in the stored order, the value is held twice while it is built again, plus about 20 bytes for each key of the objects open at once. An array holds its stored form while it grows, and its printed text or binary form while it is written |
| The statement while it runs, and as long as it is prepared | The same amount. |
| A portal | Half of that, its parameters, and the rows that it has read and not sent |
| A running or paused statement | The rows it has made, and all that its [operators](execution.md#executor) hold, such as a sort, and the answers in its [read queue](execution.md#the-read-queue), also those that are still on their way |
| An open transaction, also while its client is idle | What it has written, which keys it has read, and the older versions that an open portal can still see or a savepoint can bring back |
| A savepoint | 256 bytes |
| A statement that sleeps in `pg_sleep` | All it had reserved |

* **Memory is reserved in portions of 64 KiB,** and each session is rounded down. So small statements never ask, and an idle session can hold up to 64 KiB that nobody counts.
* **A statement asks after each batch of rows,** so it can be ahead of its reservation by one batch: about 1 MiB, or up to `tenax.result_buffer` if a function makes long texts. A subquery inside an expression runs to its end within one step, so it asks while it runs.
* **`COMMIT`, `ROLLBACK`, `ROLLBACK TO` and `RELEASE` never need memory,** so a client can always give back what its transaction holds.
* **Everything is given back** when the statement, the portal, the transaction or the session ends, however it ends.
* **Not counted:** answers that wait for their client (`tenax.send_memory`), messages that arrive (`tenax.receive_memory`), the values of settings, also those that a savepoint can bring back, and the catalog.
* **The server gives free memory back to the operating system.** Its memory task remembers the lowest level the process has ever held, and gives memory back when the process holds 256 MiB more than that. After a call it waits ten times as long as the call took, and at least a second. While calls give back less than 64 MiB, the least wait doubles each time, up to 10 seconds. The process may therefore hold up to 256 MiB more than it uses for a moment.
* **A large operator makes other clients wait.** The longest waits of another client's `SELECT 1`, measured on a busy machine with 32 threads:
  * a sort that holds about 1 GB: 36 to 48 ms at its end. It frees its rows in pieces of 1 MiB, each when its last row is handed on.
  * a hash join whose inner side has 1,500,000 rows of 200 bytes: up to 72 ms at its start and 56 to 74 ms at its end, where it frees its table in one piece.
  * a `GROUP BY` with a million groups: up to 44 ms while it runs, and 15 ms at its end.
* `work_mem` and PostgreSQL's other settings for memory can be set and shown, but limit nothing.

**How much memory to plan for.** No setting limits the memory of the whole process. Give a server, or its container, at least the sum of `tenax.statement_memory`, `tenax.send_memory` and `tenax.receive_memory`, plus 1 GiB for what no budget counts: the program, the catalog, idle sessions, the stacks of the threads and free memory that is not given back yet. With less, lower these settings until the sum fits. If a container reaches its limit, the operating system ends the server with all its sessions, while a statement that finds no room in a budget only fails with `53200`.

Binding and planning a statement is not counted either. This matters only for very large statements, such as generated ones that nest many subqueries and have hundreds of columns, when many sessions send them at once. Then plan for more, or lower `tenax.max_running_statements`, which also limits how many are planned at a time.

## Cancel requests

The process number in a cancel request says which server it belongs to ([postgres-compatibility.md](postgres-compatibility.md)). A request for this server is answered here. One for another server goes into the mailbox of that server ([ADR-0064](decisions/0064-a-cancel-finds-its-server.md)). A cancel request never needs a place, a queue position or a free connection.

**Passing on.** Requests that can be of no session, because of their process number or the length of their secret, are dropped at once. At most 64 others wait, and further ones are dropped. The passing-on task writes all that wait in one transaction, at most 20 times in a second. So a flood of invented requests costs a fixed number of commits, however large it is. The transaction reads the record of each target. A target without a record gets nothing, and because removing a record conflicts with this read, a mailbox never outlives its server. A request whose transaction surely failed is tried again for 2 seconds. One with an unknown end is not, because it could arrive twice.

**Reading.** In one transaction the owner of a mailbox reads the requests, removes them, and sets a watch on a key that every new request changes. The watch belongs to the same moment as the reading, so no request gets lost between the two. The server then compares the secret in constant time, as for a request of its own client, and never passes such a request on again. It remembers the place of the last request, so a repeated reading does not cancel twice. A request older than about 5 seconds is dropped, because it could hit a later statement.

A mailbox is removed together with the record of its server. A server that takes a free number empties the mailbox first.

## Shutdown

The first `SIGTERM` or `SIGINT` makes the server *leave*. The health check answers 404, and everything else goes on as before, also for new clients. So a load balancer has time to send new clients elsewhere, and no new connection fails. `tenax.leave_time` must therefore be longer than the time between two of its checks. When that time is over, the shutdown begins. A server that is not [ready](#start), or has a `tenax.leave_time` of 0, begins it at once.

1. The server accepts no new clients. The health check still answers 404.
2. Idle sessions, and statements that wait outside a transaction, end with `57P01`. Connections that are not logged in yet are closed without a word, except that one which waits for its [database](#databases) gets `57P01` too.
3. Running statements, and waiting ones inside a transaction, get `tenax.shutdown_timeout`. A session ends as soon as the answer to its current request is complete. So a `COMMIT` in the same request still runs, but one that the client sent behind it does not, and the transaction is rolled back.
4. Then the rest is ended with `57P01`, also a statement that waits for FoundationDB. Connections get 5 more seconds to take their last bytes.
5. The lock task finishes giving back the advisory locks of the ended sessions. Only then does the server give up its number, because others count its locks as free once the number is gone. Each of the two has 4 seconds. If FoundationDB does not answer in that time, the program ends without them, and another server removes the number later.

A second signal ends the program at once, also while the server is leaving.

The server reads both signals itself, so they must be blocked in every thread. A thread inherits this from the one that starts it. So nothing may start a task before the signals are blocked: a signal that reaches a thread without the block ends the program at once.

## Health check

With `--health-listen`, the server answers every HTTP request on a second port. Load balancers such as HAProxy, and Kubernetes, understand this without a PostgreSQL user. The port needs no login and belongs on a private network, because it can show the server's statement kinds and counts.

| Answer | Meaning |
|---|---|
| `503` | The server is not [ready](#start) yet. |
| `200` | It is ready. |
| `404` | It is leaving or [shutting down](#shutdown): open sessions stay, and new ones belong elsewhere. |
| none | It is gone, and its sessions can be cut. |

A shutdown answers `404` too, because HAProxy takes `503` for gone and cuts all sessions of the server at once, also those whose statement still has `tenax.shutdown_timeout`.

The watching task itself answers, so the check also fails when that task hangs. Once the server has started, the check looks only at the server itself, never at FoundationDB ([foundationdb.md](foundationdb.md)).

### `GET /phases`

`tenax.statement_phases` is on by default and fixed at server start; `-c tenax.statement_phases=off` turns it off. Only exact `GET /phases` with HTTP/1.0 or HTTP/1.1 is special; another method, path or version gets the answer of the table above. With the setting off, `GET /phases` answers `404` with one line naming `tenax.statement_phases`. With it on, it answers `200`, `application/json`, and a body whose `Content-Length` is its exact length.

An exchange begins when the complete frontend frame of a request has arrived and ends at the last byte of its `ReadyForQuery`, whichever writer sends it. A failed or canceled exchange also ends at `ReadyForQuery`. A simple-query batch shares one exchange and counts each statement it executed; `Prepare` counts no statement. `Flush` and a suspended portal do not end an exchange, while `Sync` does. Retries stay in one exchange; a lost client or a fatal error adds no delivered exchange.

The JSON reports `started_ns` as an identifier for the server start. It lists statement kinds with their counts: `select`, `insert`, `update`, `delete`, `copy`, `ddl`, `begin`, `commit`, `rollback`, `utility`, `several` (a batch of several kinds) and `prepare` (parse without execute). For each kind it gives counts of statements, requests, read and written bytes, conflicts, retries and clocks, and the time in queue, parse, bind, plan, version (including the catalog metadata version gate), reads, compute, commit, send, client, pipeline, advisory lock, retry backoff, other and total. The wait phases `queue`, `client`, `pipeline`, `advisory` and `backoff` include only blocked time. `version` and `reads` charge only time blocked in the client; `version` may wait for early reads too.

Every phase has a total, buckets and approximate `p50`, `p95` and `p99` percentiles; bucket upper limits are at most 6.25% above the value. When adding several servers or periods, only totals and bucket counts can be added, not percentiles. Empty kinds and buckets are omitted. The counters `lost`, `fatal`, `overflow` and `invalid` show coverage missing from the totals. The JSON holds no SQL text, parameters, query strings or secrets.

## Log

One line of JSON for each event, on standard error:

* **One line for each statement when it ends**, also if it failed or was cancelled: start, time in the queue, time until its end, rows, SQLSTATE, fingerprint, server number and process number. A statement whose client went away is logged with `08006`. The fingerprint is missing if the text was never parsed, for example because the queue was full.
* `ready` when the server is [ready](#start), `renumbered` when it had to take another number after that, `stopping` at the first signal or, without one, when a shutdown begins, and the end. Before `ready`, the server number in a line is `null`.
* `unknown_format` with the version `found` and the version `known`, when the [stored format](#an-unknown-stored-format) is not the one that the server knows.
* `trouble` with FoundationDB, with the kind of work and the error: at most one line in 10 seconds for each kind, with the number of times. Conflicts are not trouble.
* Refusals, counted: at most one line in a second for each kind. The first one is written at once. Those after it are written with the next refusal of the same kind after that second, or when the server ends.

A line never holds the text of a statement, its parameters, a message, a password or a secret. The types in `pkg/server/log/server_log.blood` have no field for them, and a test in `pkg/server/live/live_secrets_tests.blood` sends a secret on every path and searches the log for it. A new path for text from a client belongs into that test. The fingerprint comes from `libpg_query` and does not contain constants.

Writing never blocks a statement. The log task collects lines for 5 ms and writes them at once, so a server that is killed can lose the last ones. If the log task cannot keep up, lines are dropped and counted, and a later line says how many.

## Simulation

The server reaches the outside only through services: `Sockets`, `StatementTasks`, `Cluster`, `Log`, `Databases`, `Directory`, `std.sys.Clock` and `std.sys.Random`. In simulation all of them are replaced, and `Server.turn` runs unchanged on one fiber. A tape ([ADR-0063](decisions/0063-the-tape-orders-the-simulation.md)) decides every order and delay, so a failing run repeats from its token. See [testing.md](testing.md).

The tasks that wait for FoundationDB on behalf of the server have a simulation of their own in `pkg/server/cluster/`. Their real code runs for two to five servers on one `SimWorld`. The servers start, stop, crash, pause and lose the network, and their clocks run at different speeds. A small table of sessions stands in for the rest of each server.
