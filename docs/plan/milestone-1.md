# Milestone 1: Wire Protocol, Sessions, Wire PBT & `pkg/verify`

[Back to the plan](README.md)

* Implement PostgreSQL v3 wire protocol natively in `tenax-wire`: startup with protocol 3.0 and 3.2 and `NegotiateProtocolVersion`, the answer `N` to a request for encryption, parameter status, trust and SCRAM-SHA-256 authentication, simple query, extended query (`Parse`, `Bind`, `Describe`, `Execute` with a row limit, `Close`, `Flush`, `Sync`), `Terminate`, and cancel requests with a process number that names the server ([ADR-0064](../decisions/0064-a-cancel-finds-its-server.md)).
* Write the session as one plain function without sockets, storage or clock, and check it against its model ([ADR-0070](../decisions/0070-the-session-is-a-plain-function.md)).
* The message writer holds an answer back in a buffer with a limit, and knows whether a byte of it has been sent ([ADR-0065](../decisions/0065-nothing-sent-means-no-byte-left.md)). Writing to a client never blocks a task ([ADR-0066](../decisions/0066-slow-clients-hold-memory-not-threads.md)).
* The limits [before login](../foundationdb.md#before-login), and the log line [without SQL](../foundationdb.md#overload).
* Watch idle connections from a few tasks with `std.sys.Poll`, and give a connection a task of its own only while it runs a statement ([ADR-0001](../decisions/0001-fdb-callbacks.md)).
* One limited queue for statements, with the error codes and the health check of [foundationdb.md](../foundationdb.md#overload) ([ADR-0053](../decisions/0053-bounded-statement-queue.md)). There is no storage yet, so the tests use statements that are slow on purpose.
* Implement the PostgreSQL session transaction state machine (`Idle`, `InTransaction`, `FailedTransaction`).
* Implement the GUC settings registry (`SET`/`SHOW`/`RESET`), accepting unknown planner/storage GUCs from the regression suite as stored no-ops.
* Support constant evaluation: `SELECT 1`, `SELECT version()`, `SHOW server_version`, `SHOW TRANSACTION ISOLATION LEVEL`.
* Build `pkg/verify` exhaustive state-space checks for the session state machine and `std.Tape`-driven PBT for wire message framing, arbitrary TCP chunk fragmentation, pipelining, and cancel races.
* Build a runner in `testkit` for wire scripts: messages to send, and the replies recorded from PostgreSQL 18. It compares every field except process numbers, secret keys and object numbers. The first scripts are 39 of the 43 of CockroachDB ([CockroachDB's code](../choices.md#code-from-cockroachdb)), with all replies recorded anew. The other four test only what CockroachDB or PostGIS has.

## Exit criteria

* [x] `psql`, `libpq`, JDBC, `psycopg`, and `tokio-postgres` connect and execute simple and extended queries.
* [x] Through JDBC, a new connection reports the isolation level `READ COMMITTED`, and after a change the level that was set. Keycloak [refuses to start](https://github.com/keycloak/keycloak/blob/ce60841c614732531770409d53d214b48e085335/quarkus/runtime/src/main/java/org/keycloak/quarkus/runtime/storage/database/jpa/QuarkusJpaConnectionProviderFactory.java) on any other answer than `READ COMMITTED`.
* [x] With 5,000 idle connections open, new clients still connect and get answers.
* [x] With far more statements than the server can run, the rate of finished statements stays level, the rest get `53000` quickly, and `COMMIT` is never refused.
* [x] With 1,000 clients that send a query and never read the answer, other clients still get theirs, and the server closes the idle ones.
* [x] `pkg/verify` proves the session state machine has zero invalid transitions or deadlocks. A cancel that arrives at the wrong server, late or twice never disturbs another session or an idle one.
* [ ] Every step of the session model exists as a wire script. PostgreSQL 18, the model and Tenax give the same answers. The steps with a failing `COMMIT` need the deferred foreign keys of Milestone 5.
* [x] Generated broken, hostile and out-of-turn messages never crash the server, never reserve memory by an unchecked length, and always end in an answer or a closed connection. 5,000 unfinished logins do not disturb clients that are logged in.
* [x] `std.Tape` wire-framing & fragmentation PBT passes with shrinking to `bt1_` replay tokens verified.
* [x] The wire scripts that need only constant queries pass. The runner reports 100% against PostgreSQL 18, and fails on a script with one changed field.
