# The server

How the program `tenax` serves many clients with few tasks: who owns a connection, what each limit does, and how the server stops. The rules for the protocol itself are in [postgres-compatibility.md](postgres-compatibility.md). The reasons for the statement queue are in [ADR-0053](decisions/0053-bounded-statement-queue.md), and those for slow clients in [ADR-0066](decisions/0066-slow-clients-hold-memory-not-threads.md).

## Start

```
tenax serve --users FILE [--listen 127.0.0.1:5432] [--server-number 1] [--login scram|trust]
            [--database NAME]... [--health-listen ADDRESS] [-c NAME=VALUE]...
tenax user NAME [--superuser] [--iterations 4096]
```

Every value is checked once at the start. A bad one ends the program with exit code 1 and one line on standard error. A command line that cannot be read ends it with exit code 2. After a [shutdown](#shutdown), the exit code is 0 if it finished in time, and 1 otherwise.

### Options

| Option | Default | Meaning |
|---|---|---|
| `--users` | required | The file of users. |
| `--listen` | `127.0.0.1:5432` | IP address and port for clients. Port 0 takes a free port. |
| `--server-number` | 1 | From 1 to 2047. It is part of every process number. |
| `--login` | `scram` | What happens to a user whose line has no verifier. `trust` lets the user in. `scram` asks for a password and always refuses it. |
| `--database` | `postgres` | A database that clients can name. It can be repeated. |
| `--health-listen` | none | IP address and port of the [health check](#health-check). |
| `-c` | | A setting. It can be repeated, and the last value wins. |

A user with a verifier must always prove the password, also with `trust`. A user that is not in the file can never log in. With `scram`, such a user is asked for a password like everybody else, so nobody learns which names exist. With `trust` the answer is `role "..." does not exist`, as in PostgreSQL. `trust` is only for tests and closed networks.

### Settings

`-c` takes PostgreSQL's settings and the `tenax.*` settings, with PostgreSQL's units and rules for values. A `-` in a name counts as `_`.

* The settings of the [limits](#limits) set what the server does. A number without a unit is in the unit that PostgreSQL gives the setting. For `tenax.*` times this is milliseconds, and for `tenax.*` sizes it is kB.
* `scram_iterations` (default 4096) is the number of iterations of all verifiers.
* `server_version` sets the text that the server calls its version. The default is the version of PostgreSQL that Tenax follows.
* Every other setting is only a default for each session.

`SHOW` answers all of them. A session can `SET` a `tenax.*` name like any name with a dot, but this changes nothing in the server.

The server refuses to start in these cases:

* `tenax.result_buffer` is under 64 kB, or `tenax.receive_memory` is under 16 kB.
* `tenax.max_running_statements` is more than Blood can run at a time on this machine. Some tasks are kept for the server itself and for `COMMIT` and `ROLLBACK`.
* The process may not open enough files for `max_connections`, `tenax.max_unfinished_logins`, the health check and a few more.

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

## Tasks

The number of tasks is fixed when the server starts. It never grows with the number of clients.

| Task | How many | What it does |
|---|---|---|
| **Watching task** | 1 | Owns every socket, connection, queue and counter. Accepts, reads, sends, logs clients in, decides who may run, keeps all deadlines. It never waits for a client, never parses SQL and never runs a statement. |
| **Statement task** | `tenax.max_running_statements` + 4 | Takes one connection, runs its work, and gives it back. The 4 extra tasks exist so that a `COMMIT` or `ROLLBACK` always finds a free one. |
| **Log task** | 1 | Writes log lines to standard error. |

One task owns all state, so there are no locks and no races on it. A `Connection` *moves* to a statement task and moves back when the work is done. While it is away, the watching task only remembers what happened to it: cancelled, lost, or shutting down. It applies that when the connection returns: first the loss, then the shutdown, then the cancel. A cancel belongs to the request that ran when it came. If a part of that request is already committed, as in `COMMIT; SELECT ...`, it ends the statement behind it. If the answer to the request is complete, the cancel is dropped, so it never hits the next one.

The watching task also keeps the deadline of [`statement_timeout`](#limits) for a statement that waits or sleeps. A statement task looks at it before each piece of work, because a statement that is computing cannot be interrupted. A `Connection` has no clock: its caller tells it the time (`tell_time`), and it answers with the deadline (`statement_deadline`).

A socket event names its client by a number that is never used twice. An event that was reported before its client left therefore finds nobody. The session number of a client that left is free again only at the end of the turn.

A statement task keeps a connection as long as one answer continues, but at most about 10 milliseconds beyond the statement that is running, and only until the answer has reached `tenax.result_buffer`. Then it gives the connection back. It never goes on with the next request, and a task that ends a transaction without a place never goes on with the statement behind it.

The watching task does check passwords. A SCRAM check on the server costs only three short hashes, because the slow repeated hashing happens in the client and when a verifier is made.

## Life of a connection

1. **Accepted.** At most 64 connections are accepted in one turn, so a flood of them does not delay the others. If the process has no free file descriptors, the server stops accepting for a moment.
2. **Logging in.** Counts as an unfinished login until the login is complete or refused. `authentication_timeout` limits the whole time.
3. **Idle.** Only data: the connection and its socket. No task and no buffer.
4. **Waiting.** It has something to run and stands in the queue. It costs no task.
5. **Running.** It is with a statement task.
6. **Sleeping.** `pg_sleep` keeps its place in the limit of running statements, but no task.
7. **Sending.** Bytes that the client has not taken yet stay in memory. The watching task sends them when the socket takes more. A buffer doubles when it grows, so the statement task copies a large answer into one that fits before it hands it over. With 1,000 slow clients the unused room would cost more than 1 GB.

While a connection waits, runs or sleeps, the server still notices when its client goes away. A client that closes its sending side counts as gone, also if it could still read.

## The statement queue

* A connection has a *place* from the moment its statement starts until the answer is complete, the client has to send something, or the client is too slow to take the answer. At most `tenax.max_running_statements` places exist.
* At most `tenax.max_waiting_statements` wait for a place, each at most `tenax.queue_timeout`. When the queue is full or the time is over, the statement fails at once with SQLSTATE `53000`.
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
| `tenax.queue_timeout` | 1 s | `53000` |
| `statement_timeout` | 0 (none) | The statement fails with `57014`. Each session can set it. |
| `tenax.result_buffer` | 16 MiB | The server stops making the answer until the client has taken enough of it. |
| `tenax.client_write_timeout` | 30 s | A client that takes no byte for this long is disconnected. |
| `tenax.receive_memory` | 256 MiB | A message larger than 16 KiB that does not fit any more is thrown away while it arrives, and its statement fails with `53200`. |
| `tenax.send_memory` | 1 GiB | The client that has gone longest without taking a byte is disconnected. |
| `tenax.shutdown_timeout` | 5 s | What still runs is cancelled. |
| `tcp_keepalives_idle`, `tcp_keepalives_interval`, `tcp_keepalives_count`, `tcp_user_timeout` | 0 | 0 means the value of the operating system. |

The clock of `statement_timeout` follows PostgreSQL's:

* Each statement of a simple query has its own time. It starts with the value that holds at that moment, so a `SET` earlier in the same string counts. The time to parse the string belongs to the first statement.
* In the extended protocol it starts with the first `Parse`, `Bind`, `Describe` or `Execute`, and stops when an `Execute` has returned its last row, and at `Sync`. It goes on while the client is silent. If it runs out then, the error comes with the next message, and that message is not done.
* A function call has a time too.
* The time in the queue counts. `COMMIT` and `ROLLBACK` have no limit.

Messages have limits that are not settings:

* A message of more than 64 MiB is thrown away like one that finds no memory, and its statement fails with `53200`.
* The server reads at most 8 KiB from a client in one turn. Only a message that has its memory is read faster, 64 KiB at a time.
* The watching task reads messages, so a large one must not hold up the other clients: each pass over 64 MiB takes 8 to 13 ms. The text of a `Query` or `Parse` is therefore checked and put together while it arrives, and a value that fills more than half of the read buffer takes the buffer over instead of being copied. Freeing a lot of memory in one piece stops every thread that needs memory, about 0.1 ms per MiB, also when a statement task does it.
* A client that has begun a message larger than 16 KiB must send something every 60 seconds. If it does not, it is disconnected without a word, because the memory for the message is kept for it.

**The memory of the parser has no limit yet.** While a statement is parsed, it can take about 110 times the size of its text (`1+1+1+...`), and a text of many small statements about 180 times. One client that is logged in can so take several GB for a moment. The budget for the memory of a statement comes in Milestone 3. Until then, whoever may log in must be trusted this far.

A refusal happens only after the start-up packet is read, because only then does the server know whether it is a cancel request. So the server also holds the sockets of clients that it will refuse, at most `tenax.max_unfinished_logins` of them. When one more arrives, it closes the one that came first, without a word. This way clients that connect and stay silent cannot keep a cancel request out.

## Cancel requests

The process number in a cancel request says which server it belongs to ([postgres-compatibility.md](postgres-compatibility.md)). A request for this server is answered here. One for another server is dropped until servers can reach each other in Milestone 2; the place for it is `Server.pass_on_cancel`. A cancel request never needs a place, a queue position or a free connection.

## Shutdown

The first `SIGTERM` or `SIGINT` starts it:

1. The server accepts no new clients, and the health check answers 503.
2. Idle sessions, and statements that wait outside a transaction, end with `57P01`. Connections that are not logged in yet are closed without a word.
3. Running statements, and waiting ones inside a transaction, get `tenax.shutdown_timeout`. A session ends as soon as the answer to its current request is complete. So a `COMMIT` in the same request still runs, but one that the client sent behind it does not, and the transaction is rolled back.
4. Then the rest is ended with `57P01`. Connections get 5 more seconds to take their last bytes, and after that the program ends.

A second signal ends the program at once.

## Health check

With `--health-listen`, the server answers every HTTP request on a second port: `200` while it serves, `503` while it stops. Load balancers such as HAProxy, and Kubernetes, understand this without a PostgreSQL user. The watching task itself answers, so the check also fails when that task hangs. It looks only at the server itself, never at FoundationDB ([foundationdb.md](foundationdb.md)).

## Log

One line of JSON for each event, on standard error:

* **One line for each statement when it ends**, also if it failed or was cancelled: start, time in the queue, time until its end, rows, SQLSTATE, fingerprint, server number and process number. A statement whose client went away is logged with `08006`. The fingerprint is missing if the text was never parsed, for example because the queue was full.
* The start, the start of a shutdown, and the end.
* Refusals, counted: at most one line in a second for each kind. The first one is written at once. Those after it are written with the next refusal of the same kind after that second, or when the server ends.

A line never holds the text of a statement, its parameters, a message, a password or a secret. The types in `pkg/server/log/server_log.blood` have no field for them, and a test in `pkg/server/live/live_secrets_tests.blood` sends a secret on every path and searches the log for it. A new path for text from a client belongs into that test. The fingerprint comes from `libpg_query` and does not contain constants.

Writing never blocks a statement. If the log task cannot keep up, lines are dropped and counted, and a later line says how many.

## Simulation

The server reaches the outside only through services: `Sockets`, `StatementTasks`, `ServerLog`, `Directory`, `std.sys.Clock` and `std.sys.Random`. In simulation all of them are replaced, and `Server.turn` runs unchanged on one fiber. A tape ([ADR-0063](decisions/0063-the-tape-orders-the-simulation.md)) decides every order and delay, so a failing run repeats from its token. See [testing.md](testing.md).
