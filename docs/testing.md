# Testing

How Tenax is tested: generated input, deterministic simulation, PostgreSQL's own regression suite, and real clusters with real failures.

* **PBT** is property-based testing: state a rule, check it against generated input, shrink any failure to its smallest form.
* **DST** is deterministic simulation testing: run several nodes with a simulated clock, network and store, so that a seed replays exactly.

Related: [workflow.md](workflow.md) for what CI runs on every push, [ADR-0003](decisions/0003-simulation-speed.md) for the speed and limits of simulation.

## The default method

Records: [ADR-0037](decisions/0037-generated-input-and-simulation.md), [test first](choices.md#test-first)

**DST and PBT are the default engineering methodology, not an afterthought.**

* **PBT-first everywhere:** Never rely solely on hand-picked example tests when a general invariant can be stated. Every codec, type, operator, wire message, FDB RPC frame, binder rule, planner rewrite, executor operator, and state machine must have property-based tests driven by `std.Tape` with automatic shrinking to `bt1_` replay tokens.
* **DST-first everywhere:** Every concurrent, stateful, multi-step, or distributed behavior—whether single-node session pipelining, background GC, multi-node SQL + FDB clusters, native FDB wire-client failover, online DDL, or `PL/pgSQL` exception handling—must be engineered to run deterministically under `Tasks.Deterministic` + `SimClock` + `SimNet` + `SimKvStore`, with *both* client workloads and fault schedules drawn from `std.Tape`.

**Test first:** Write the failing test before the code, and see it fail for the expected reason. The `tdd` skill gives the steps, and shows where to start for each kind of change.

**The repository is tested too:** `testkit/architecture_tests.blood` checks how packages may use each other, what their manifests list and what only some of them may use, and `testkit/comments_tests.blood` that our own code holds no comment.
`testkit/sleep_call_tests.blood` checks that Blood code gets a statement that sleeps only from `wire.sleep_call`, because some network filters cut every connection that carries one.

## Simulation, generated input and model checking

Records: [ADR-0037](decisions/0037-generated-input-and-simulation.md), [ADR-0003](decisions/0003-simulation-speed.md), [ADR-0004](decisions/0004-fdbserver-simulator-bridge.md), [ADR-0063](decisions/0063-the-tape-orders-the-simulation.md), [ADR-0070](decisions/0070-the-session-is-a-plain-function.md)

DST and PBT are architectural primitives across the entire workspace, not optional test suites:
* **Capability-based determinism:** All storage (`KvStore`), networking (`Net`), wall clock (`Clock`), RNG (`Rng`), and concurrency (`Tasks`) are Blood `needs` capabilities swapped statically with `provide`.
* **Unified `std.Tape` shrinking:** Randomized client workloads, simulated fault schedules (partitions, packet drops, blackholes, clock jumps, kills) and the order of events draw from `std.Tape`. A failure shrinks to a small reproducer with a `bt1_` replay token that is committed to CI. Shrinking is a search, so the result is small but not always the smallest.
* **The order of events is on the tape too.** In Blood, `Tasks.Deterministic` picks the next task from a private generator that the tape does not see. A seed for that generator can repeat an order, but shrinking cannot make it simpler. So every operation of `SimKvStore` and `SimNet` sleeps for a simulated time drawn from the tape, where 0 means the ordinary order. Mostly it is 0. Otherwise the tape first gives a size (1, 10, 100, 1,000 and so on) and then a number of that size. If delays were drawn evenly between 0 and a maximum, one operation would fall behind ten others that follow each other about once in 40 million times. The number of the node is added, so that no two nodes wake together. Never number the sleeps in the order they begin, because that order comes from the private generator. Each trial begins with `std.tasks.fiber_seed` and a number from the tape, for the choices that remain inside a node. Without this call a token of `verify.property` may not repeat its failure, because only `verify.simulate` seeds the generator itself.
* **Where the order matters:** at the read version, the commit, a message, and shared memory inside a node (locks, the catalog cache). A read at a fixed version gives the same answer whenever it runs.
* **Every campaign has goals that must happen,** and fails if one never did (`verify.ReachTracker`). They are named before the test is written. The first ones: a commit with an unknown outcome that landed, one that did not, and one that landed after the client saw the error; `08007` because the marker may have been swept; an automatic retry, and one that was refused because something was sent; two open transactions that write the same key; a renewed snapshot, and one that could not be renewed; a schema change that aborts a writer, and one that leaves another alone; a transaction older than a schema change that reads after it; an operation that stays open while at least twenty others finish; every fault once switched on and once off.
* **Rare outcomes need a cause.** `08007`, a commit that was fenced, a snapshot that could not be renewed, and a refused statement may appear only if the run contains a fault, a conflict or an overload that explains them. Otherwise the run fails, because a correct answer to a fault that never happened hides a bug. In a run without faults, conflicts and overload none of them may appear.
* **Goals decide the number of runs.** Count in how many runs a goal was reached, not how often. For *m* goals that a run reaches with a chance of at least *p*, `(ln m + ln(1/e)) / p` fresh runs reach all of them, except with chance *e*. Seeds that never change learn nothing new, so the deep tests draw new ones.
* **Each run draws its own shape:** mostly few nodes and few keys, sometimes many, and a random subset of the kinds of statements and faults (`swarm_mask`, `swarm_fault_mask`).
* **Every step fails once.** Short scenarios run again and again: the Nth store operation fails, is slow, or its node stops, once and then from there on. The Nth reservation of memory is refused in the same way. Afterwards nothing may be left over: no reserved memory, no open transaction, no read without an answer, and the session answers the next statement.
* **Every run ends quietly.** The faults stop, and each surviving session must complete a read and a write. A test names the outcomes that a fault may cause, never "any error".
* **Where it runs:** In Blood 0.0.22, `Tasks.Deterministic` interleaves tasks only in the interpreter (`blood test --engine vm`); natively, its forks run inline. Multi-node DST therefore runs interpreted. [ADR-0003](decisions/0003-simulation-speed.md) says how fast that is.
* **Every simulation carries the tag `simulation`**, so `blood test --tag simulation` runs only them and `blood test --skip-tag simulation` leaves them out.
* **Limits of the interpreter:** One seed may hold at most 64 MiB of memory at a time. Prefer many short seeds to a few long ones. A test over the limit is *refused* (exit status 2), not failed: CI must treat that as a failure. The interpreter cannot call C, so simulated workloads start from ASTs or pre-parsed trees, never from SQL text.
* **Native tests:** Anything that calls C, such as the FDB conformance PBT, runs natively and shrinks through `pkg/verify`'s in-process driver.
* **Built-in model checking (`pkg/verify`):** Goes through every state of a small model: wire sessions, the [marker and its clean-up](transactions.md#unknown-commits), [renewing the snapshot](transactions.md#renewing-the-snapshot), [sequence epochs](transactions.md#sequences), [online DDL](catalog.md#online-schema-changes).
  * Code that is a plain function from state and event to state and answer is checked **itself** against the model (`Spec.refine_out`). The session and the cache of sequence blocks are written that way.
  * Protocols that wait in the middle, such as resolving an unknown commit, share only their *decision* with the model: the model calls the same function as the server. The code around it is tested against the simulated store, where a commit can land before, during and after it is resolved.
  * **[`testkit prove`](../testkit/README.md#proofs)** checks the large models of transactions: renewing, the marker, and foreign keys. `blood test` checks small sizes of the same models. Each model must also find every mistake on its list, because a proof that cannot fail proves nothing.
  * PostgreSQL judges the model of the session: each of its steps becomes a [wire script](../testkit/README.md#scripts-from-the-session-model), recorded from PostgreSQL 18. The model is written by somebody who has not seen the function, and the other way round. The only step that PostgreSQL cannot judge is a commit that [PostgreSQL loses](postgres-compatibility.md#the-session).
  * The small models cannot hold every combination. So long random conversations, with several names in use at once, are compared with the same model.
  * The result holds for the size that was checked, such as three transactions. Say that size.
* **Stateful `SimKvStore` ↔ FDB 8.0 conformance PBT:** Continuously prove `SimKvStore` matches real FDB 8.0.1+ by firing identical `std.Tape`-generated random sequences of reads, range scans, writes, clears, conflict ranges, and concurrent commits against both backends. The sequences hold invalid requests too: keys, values and transactions that are too large, read versions that are too old or in the future, and requests that break two rules at once. Both must give the same error code. A stand-in is most often wrong there: in a [study of cloud emulators](https://tianyin.github.io/pub/cloudtest.pdf), 94 of 255 functions answered differently from the real service.
  * **A complete table as well.** Random sequences miss rare combinations. So a table sorts every input and state into a few classes, such as "key: ordinary, just at the limit, too long", and every combination with no, one and two broken rules runs once against both. Two broken rules show which error comes first. The idea comes from [a study at AWS](https://www.usenix.org/system/files/osdi26-jaber.pdf).
  * **The stored data is compared too,** after each step, because two stores can give the same answer and keep different data.
* **Every order of two small transactions:** All pairs of transactions with up to two acts each, over two keys and one range, run in every possible order, and again with a renewed snapshot between any two steps. Each result must fit the order of the commits, and each `40001` must have a cause. Random runs probably meet most of these, but only the complete list makes it certain for this size.
* **Large runs without faults:** Faults keep a run small, and a small run never reaches a limit. [Turso](https://finance.biggo.com/news/202509030754_Turso_SQLite_Rewrite_1GB_Bug) missed a bug that damaged every database over 1 GB, because its injected faults kept the databases below that size. So from Milestone 4 on, some native runs on a real FoundationDB have no faults at all, and cross every limit: the size of a key, a value and a transaction, the pieces of a large row, five seconds, and the splitting of a range.
* **Full-stack `fdbserver` 8.0 simulation (Phase 2):** Load Tenax workloads as a shared library into the unmodified, released `fdbserver` 8.0 and run them under its Buggify simulator for end-to-end storage + SQL fault verification. FoundationDB is never built from source for this.

### The simulated server

The files in `pkg/server/simulation/` test the loop of the program `tenax` ([server.md](server.md#simulation)). `Server.turn` runs unchanged on one fiber. Sockets, clock, statement tasks, log and random bytes are simulated, and up to eight clients talk to it.

* **The tape decides everything:** the limits, what each client does, every delay, how many bytes a read or a write moves, and the order of what the server is told. So a token repeats a run exactly.
* **The clients are good and bad:** they work, sleep, read slowly or not at all, vanish, stay silent, or send cancel requests. Signals come at any moment.
* **A model judges every answer.** `53000`, `53200`, `53300`, `57014`, `57P01` and a closed connection need a cause in the same run. The limits, the deadlines, the order of the queue and the log are checked too.
* **It has goals,** and fails if one was never reached. A failure prints its events and a token. Put the token into `regress:`.
* **Scenarios** tell one exact story for each rule. There every choice of the tape is 0.
* **What it cannot see:** real sockets, real threads and the C parser. A statement runs in one step there, so two tasks never touch memory at the same time.

### The simulation of sessions

The files `overlapping_*_tests.blood` in the same directory test the [transaction of a session](server.md#the-transaction-of-a-session). A few connections of one server talk to one simulated store at the same time, in the interpreter, beside the task that renews snapshots.

* **The harness reads and writes for the statements,** in the transaction that the session lends to a statement. So overlapping reads and writes do not wait for the SQL that makes them.
* **The [history checker](#the-history-checker) judges** what each client was told against what landed. Once all clients are gone, no transaction may be open or listed for renewal.
* **Clients are lost, cancel or are shut down** while a statement waits, while the block rests and during the commit.
* **Each scene has variants that reach its goals with any seed.** One more test draws the scenes.

### The simulated store

`SimKvStore` in `pkg/storage/sim/` is FoundationDB in memory, for tests. All servers of a simulation share one `SimWorld`, and each has a layer with its own server number. Everything follows from the limits, the plan and the clock, so the same plan gives the same events, whatever order the tasks run in.

* **`SimLimits`** holds FoundationDB's limits and all delays. The defaults are the real limits. A test can make them small.
* **`SimPlan`** holds the faults, and `SimPlan.draw` takes them from the tape. A test can also write them down: request number 3 of server 1 is slow, or waits until request number 5 of server 0 has happened (`Held`), or commit number 2 of server 0 fails in a certain way (`FailedCommit`). An empty plan has no faults.
* **The faults:** slow requests and answers, held requests, refused commits, commits with an unknown outcome that happened, did not happen, or happen after the client saw the error, several commits with one version, a connection that loses one direction, a recovery that ends all open transactions, and a wrong wall clock.
* **Prepare a database once.** `SimWorld.continued` starts a new world with the data of another one and with its own plan. A test with many runs makes its catalog and tables once and begins each run from there. Give the runs other random bytes than the preparation, or their commits find its markers.
* **For the checks,** `SimWorld` gives all commits in their order (`landings`), the data (`contents`), how often each fault did something (`counts`), and all events as text (`events`).
* **The judge of the store is FoundationDB itself.** [`testkit store`](../testkit/README.md#the-simulated-store-against-foundationdb) runs the same scripts on both and compares every answer, every error code and the data after each step.
* **What is simpler than in FoundationDB:** Versions grow evenly with the time. Data has one copy, so a read never waits for a storage server that lags behind. Two transactions of one server do not share a watch or a read version. After a recovery, old versions can still be read. There is no batch priority and no limit on the speed of commits.
* **In the interpreter** a cancelled scope is invisible ([why](blood-problems.md#reported)), so a simulation there must cancel reads with `stop_read` or `cancel`.

### New seeds in every run

CI runs every test with the seed that stands in its file. The [deep tests](workflow.md#the-deep-tests) give each one a new seed: [`testkit reseed`](../testkit/README.md#new-seeds) writes other numbers into the test files, runs `blood test` on the files whose tests can draw something new with them, and puts the files back. The other files would get the same input as in CI. Blood's own `--seeds` cannot do this, because it skips every test that does not take a seed as a parameter, and still succeeds.

* **Write the seed where `reseed` can change it:** as a plain integer in the call (`seed: 7`), or as a constant with a name that ends in `_SEED`. The same holds for `trials:` and `_TRIALS`. `testkit/reseed_tests.blood` fails in CI if a test has no seed, or one that `reseed` cannot reach, and says what to write instead.
* **A goal must be reached with any seed,** not only with the one in the file. If a run misses one, make the case more frequent in the generator, or run more trials. Never remove the goal. `testkit reseed --share 5` runs a fifth of the trials, which shows quickly which goals have little room.
* **Only a test that repeats one known failure keeps its seed.** `KEPT_SEEDS` in `testkit/reseed.blood` lists these tests with their reasons.
* **`reseed` finds the files to run by the names in their code.** A file runs if it holds a seed, names a `*_SEED` constant, or uses the name of a function, constant, layer or struct that does, also through others. It does not look inside texts, so it does not see a name that stands only in a `${...}` hole.
* **A test that takes a seed, in a file that the deep tests run with many seeds, carries the tag `many_seeds`.** The run with new seeds leaves it out, and the jobs with many seeds draw its cases. `testkit/reseed_tests.blood` checks the tag.

### The tests of transactions

The package `tenax-txn` has four kinds of test, and each finds what the others cannot.

| Test | What it does | What it finds |
|---|---|---|
| Stateful comparison | Runs a random history of commands, savepoints, reads, scans, locks, renewals and expiries on two transactions and compares every answer with a naive reference that copies all data. Some tests put a mistake into the reference and require it to be found. | Wrong read sights, savepoints, command numbers, scan portions and renewals. |
| Simulation | Runs a few simulated servers with sessions, one renewer per server and a sweeper in the interpreter; faults come from the tape. | Races between servers, renewers and the sweeper, and the truth told after unknown commits, losses and sweeps. |
| Orders | Runs [every order of two small transactions](../testkit/README.md#orders-of-two-transactions), also with one renewal in between, on the simulated store and on FoundationDB. | A wrong order or `40001` cause, or a lock that did not hold, in the complete list of small pairs. |
| Proofs | [`testkit prove`](../testkit/README.md#proofs) visits every state of the small models of renewing, the marker and foreign keys. | An order of events in those protocols that breaks a rule, within the size of the model. |

The simulation has no judge of its own. It records what every transaction did and was told, and the [history checker](#the-history-checker) judges the record.

* **The record is made beside the code under test.** What a transaction read and was told is noted where the client gets it, and what the store did to it is noted beneath `tenax-txn`. The read version comes from `tenax-txn` itself: a wrong one breaks `ReadVersion` or `RealTime`, unless it still fits all reads and times.
* **Every rare answer needs a cause.** `08007` is always a permitted answer for a client, so without this rule a resolver that always gives up would pass.

For more seeds, name the first one and their number: `BLOOD_TEST_TIMEOUT_MS=1200000 blood test pkg/txn/simulation/simulation_tests.blood --seeds 100:100`. With `--seeds`, set `BLOOD_TEST_TIMEOUT_MS`, because `--timeout` then needs the form TEST=SEC. Tokens may not repeat a failure exactly ([why](#simulation-generated-input-and-model-checking)).

### The tests of the catalog

The package `tenax-catalog` has two kinds of test for transactions that overlap. Both use one plain model of schemas, tables, indexes and views, which also says what each schema change affects. The model follows [catalog.md](catalog.md#which-transactions-a-schema-change-aborts), not the code.

| Test | What it does | What it finds |
|---|---|---|
| Stateful comparison | Runs a random history of commands, savepoints, schema changes, row writes and renewals on one transaction, or on two that alternate. The model copies its whole state at each savepoint. After every step all lookups must agree. | A rollback that forgets or keeps too much, a wrong refusal, and a catalog that differs from a fresh one after the commit. |
| Simulation | Runs a few simulated servers in the interpreter, each with its cache, its OIDs and a renewer. Writers and schema changes meet on few objects. | Races between schema changes, writers, reloads and renewals on several servers. |

Beside each table the simulation keeps an ordinary row that says what the last schema change made of it. Whoever looks the table up also reads that row at its snapshot. **The catalog and the row must always agree,** because a transaction uses the catalog of its own read version. The judge checks these rules too:

* **A writer that landed used nothing that another had changed** between the version at which it declared the use and its own landing.
* **Every `40001` has a cause:** after the first snapshot of the transaction, another one landed and changed an object, a name or a dependency that it had used. Any other failure needs a fault in the plan.
* **The entries fit together:** both sides of every dependency exist, every relation has its schema, its columns and its layout, every index its table, every view its rule, and no two objects share a name.
* **An updated cache equals a freshly loaded catalog** of the same version.
* **The landed schema changes, one after the other, give the catalog at the end,** and no OID is given out twice.
* **After the faults** every session can look something up, change the schema and write.

Some tests put a mistake into the session or into the model, and require it to be found. For more seeds, use the command of the section above with `pkg/catalog/simulation/catalog_seeds_tests.blood`.

### The simulation of whole servers

The simulations above each hold one part of a server. The files in `pkg/server/whole/` put the parts together, because some mistakes need two of them: a server that sweeps the marker of another one's commit, or a format that is raised between a write and its commit. Each simulated server runs the background tasks of the program `tenax`, and one more that renews snapshots. Sessions change data and schemas on the catalog that their server opened, and all servers share one `SimWorld`.

* **It has no model and no judge of its own.** The [history checker](#the-history-checker), the rules of the [catalog](#the-tests-of-the-catalog) and the rules of the cluster judge the same run. A few rules join them, such as: after the format is raised, no write of an old server lands.
* **Each scene has its own goals,** and one more scene draws any faults, pauses and crashes. A scene is short, because a whole server uses much of the [interpreter's memory](#simulation-generated-input-and-model-checking).
* **One scene has all faults at once,** while three to five servers do the errands of `history/errand.blood`: transfers, appends and claims, beside schema changes. One server loses one direction, one loses both, one crashes, one has a wrong clock, FoundationDB stands still for a moment, and commits stay unknown. The [real cluster](../testkit/README.md#faults-on-a-real-cluster) runs the same errands with the same judges.
* **That scene shrinks.** Each errand and each fault is drawn as one number, and 0 leaves it out. So a failure becomes a short story with few servers, errands and faults. A plain `blood test` prints the token as it was drawn, and `--seeds` also makes it small.
* **Some tests plant a mistake** through a capability or a setting, and require it to be found.
* **What it cannot see:** the wire protocol, `Server.turn` and SQL. The [simulated server](#the-simulated-server) covers the first two.

For more seeds, use the command above with `pkg/server/whole/whole_simulation_tests.blood`.

### The simulation of constraints

The files in `pkg/server/constraints/` run sessions on several servers that add, move and delete parents and children and change both columns of one `CHECK` rule, with faults and renewals. In some runs the foreign keys are deferrable, and the sessions also use `SET CONSTRAINTS`. A plain model, written from PostgreSQL's rules, replays the landed transactions in the order of their landings.

* **It finds** an answer other than the model's, a stored row that breaks a constraint, a wrong report of a commit, and a `40001` although no committed transaction wrote a [key](transactions.md#foreign-keys) that the failed one may have relied on. Some tests drop or add a conflict range, or build a mistake into the deferred checks, and require this to be found.
* **What it cannot see:** one statement runs at a time, so two statements never read or check at the same moment, and only a fault makes a commit land late. Keys are single integer columns, and statements name rows by their primary key. It does not judge which of several broken rules is reported. A `40001` is excused by the keys of a deferred check from the statement that queued it, also if the check never runs. `MATCH FULL`, schema changes and the wire protocol are not in it.

## Comparison modes

Records: [ADR-0035](decisions/0035-two-comparison-modes.md), [ADR-0033](decisions/0033-postgresql-test-suite.md)

`tenax-testkit` evaluates every PostgreSQL regression file in two modes and reports both on the scoreboard:
* **strict:** Byte-for-byte identical to frozen PostgreSQL expected output.
* **order-aware:** Identical except queries lacking a top-level `ORDER BY` compare result rows as an unordered multiset, and so do rows of `COPY table TO` and the rows of an `EXECUTE` whose prepared query has no `ORDER BY`.

Milestone gates use **order-aware** mode; every non-order discrepancy must either be fixed or logged in the owner-approved [ledger](#the-ledger-testkitledgertoml).

## The same tests under other settings

Record: [ADR-0049](decisions/0049-internal-settings.md)

A test that passes takes one path through the code. With other internal settings it takes another path, and the answer must stay the same. So every internal size, such as rows per batch, bytes per read, the length of a sequence block or of a `COPY` chunk, is a field of one settings record.

* In simulation and property tests the values are drawn from the `std.Tape`, and 0 means the production value. A failure so shrinks to the one setting that matters.
* `testkit` runs the milestone's regression files again under each of these: the smallest sizes, and every autocommit statement forced to retry once. Each statement must give the same result as in the normal run. Only sequence numbers may differ, because a retry leaves gaps.
* These settings are given by the tests. The released server has no switch for them, only [`testkit serve`](../testkit/README.md#a-server-for-tests) has.

## Regression tiers

Records: [ADR-0036](decisions/0036-three-tiers.md), [no special cases for tests](choices.md#no-special-cases-for-tests)

Exact file assignments are derived from PostgreSQL 18's `parallel_schedule` during Milestone 0 and locked in `testkit/tiers.toml`. Only the project owner may reclassify a file between tiers.

| Tier | Contents | Gate |
|---|---|---|
| **Tier A** | Core scalar types, expressions, basic DDL/DML, `SELECT`, joins, aggregates, subqueries, CTEs, set ops, transactions, savepoints, constraints, B-tree indexes, sequences, `COPY`, prepared statements (plus any M0-audited `test_setup.sql` prerequisites). | Phase 1 (MVP) — 100% pass (order-aware), plus a share of the [core statements](#the-core-statements) |
| **Tier B** | `PL/pgSQL`, SQL functions, triggers, complex/updatable views, materialized views, window functions, `GROUPING SETS`, arrays, `JSON`/`JSONB`, ranges, enums, domains, GIN indexes, full-text search, ICU collations, declarative partitioning, `MERGE`, roles/privileges, RLS, generated columns. | Phase 3 (v1.0) — 100% pass (order-aware) |
| **Tier C** | Physical storage & maintenance tests: `ctid`, physical `VACUUM`/page counts, tablespaces, `GiST`/`SP-GiST`/`BRIN`/hash index internals, replica identity, 2PC, `EXPLAIN` plan-shape tests. The [isolation tests](#isolation-tests) are a suite of their own. | Permanently out of scope; tracked on scoreboard |

### The core statements

Records: [ADR-0043](decisions/0043-core-statements.md), [a small part of arrays](choices.md#a-small-part-of-arrays)

Whole files say little about joins, constraints or sequences, because every such file also needs some Tier B feature. So Phase 1 has a second gate that counts single statements: the 8,965 statements in the [37 core files](audit/tier-a-dependencies.md#the-core-files) that need only Tier A.

* 93% must pass at the end of [Milestone 6](plan/milestone-6.md), set by the owner. The share that was reached may never fall.
* It cannot be 100%, because some of these statements read rows that a Tier B statement wrote.
* A statement counts as passed in order-aware mode, as on the scoreboard.

Milestone 5 also builds [what real applications need](plan/milestone-5.5.md), such as some of arrays, stored JSON and deferrable foreign keys. In the tiers and the audit, all of that still counts as Tier B.

### Isolation tests

Records: [ADR-0052](decisions/0052-isolation-suites.md), [ADR-0050](decisions/0050-serial-order.md), [ADR-0060](decisions/0060-judge-tenax-by-commit-order.md)

Three more suites test transactions that overlap: PostgreSQL's 124 isolation specs, vendored and frozen like the regression suite, 14 scenarios adapted from [Hermitage](../testkit/hermitage/README.md), and copies of the specs of [group 2](audit/isolation-specs.md#group-2-judged-by-serial-orders) and three from YugabyteDB, adapted in `testkit/isolation/` so that the order of the commits can judge them, beside `lock-table`, a spec of our own. PostgreSQL's own `isolationtester` runs all of them. They have their own scoreboards and count in no tier. The [plan](plan/README.md) says from which milestone Tenax must pass which of them.

* **Text:** On the PostgreSQL oracle, CI requires every byte to be the same. For Tenax that is often the wrong question, because PostgreSQL waits for locks and Tenax does not. [audit/isolation-specs.md](audit/isolation-specs.md) sorts the specs by what they can say about Tenax.
* **Serial orders:** For Hermitage and the adapted specs, `testkit` also checks that the committed transactions read and leave the same rows as in some one-after-another order that really ran on PostgreSQL. At least one must commit. [testkit/README.md](../testkit/README.md#the-serial-order-check) says how it decides and what it cannot see.
* **Stricter for Tenax, from Milestone 3:** The order must be the one in which the transactions committed. One that only read takes its place at its first statement, or at its last [renewal](transactions.md#renewing-the-snapshot). And every `40001` must have a reason: after the failed transaction began, another session committed a transaction that wrote. So a stale read that changes a result fails, and so does a conflict that nothing can explain. A conflict with an unrelated write still passes here, so the next two rules cover it.
* **FoundationDB names the cause, from Milestone 3:** In tests, the [wrapper around `KvStore`](#the-history-checker) switches on `report_conflicting_keys`. For each conflict FoundationDB then says which of the recorded ranges were hit. The test names the table or index, and finds the commit that wrote there. If there is none, that is a bug. The report can leave out some ranges, but those it names were really hit. A transaction that is too old gets no report.
* **Needless conflicts, from Milestone 3:** For every kind of plan, two transactions touch rows that have nothing to do with each other, at the same time. Both must commit. A second test changes a row that the first one depends on, also one that was filtered out, and exactly one must commit. The deep tests count the `40001` errors of the drawn replay, the orders of two transactions and the adapted isolation tests. They fail if a count is above what [testkit/conflicts.toml](../testkit/conflicts.toml) allows.

### Borrowed scenarios

Records: [borrowed tests](choices.md#borrowed-tests), [ADR-0050](decisions/0050-serial-order.md)

A few SQL files come from other open projects, for cases that PostgreSQL's suite does not have. CockroachDB ([CockroachDB's code](choices.md#code-from-cockroachdb)) and YugabyteDB (Apache License 2.0, outside `managed/` and `troubleshoot/`) are the sources so far.

* A file is taken only if it tests something the regression suite does not, and only after the owner has approved it. The [plan](plan/README.md) names the files.
* Only the statements are taken, without settings, hints and syntax that PostgreSQL lacks. Where a result depends on the order of rows that the statement does not fix, the conversion adds or completes an `ORDER BY`, with no more columns than that needs. The expected output is always recorded from PostgreSQL 18, never copied. Where the source expects something else, find out why: those are the interesting places.
* Once recorded, the files are frozen like PostgreSQL's. Each names its source, and `NOTICE` lists them.
* They count in no tier and have a row of their own on the scoreboard.
* CockroachDB's wire scripts follow the same rules, and have a scoreboard of their own. [testkit/README.md](../testkit/README.md#wire-scripts) says how they work and what they do not compare.
* Scenarios with several sessions are not judged by PostgreSQL's text, because PostgreSQL waits for locks and Tenax does not. They follow the stricter rule of the [isolation tests](#isolation-tests), and at least one transaction must commit.

## The ledger (`testkit/ledger.toml`)

Records: [ADR-0036](decisions/0036-three-tiers.md), [PostgreSQL's bugs](choices.md#postgresqls-bugs)

Any accepted difference inside Tier A or Tier B must be explicitly recorded with `(file, statement, category, one-line justification)` and approved by the owner. Allowed categories: `plan-output`, `physical`, `unordered-limit`, `concurrency-model`, `out-of-scope`, and `postgres-bug`, whose reason must name the proof that PostgreSQL is wrong. The CI scoreboard always prints **ledger count alongside pass rate** so ledger growth cannot mask regressions.

## The nine layers

Records: [ADR-0037](decisions/0037-generated-input-and-simulation.md), [ADR-0034](decisions/0034-postgresql-as-oracle.md), [real clusters early](choices.md#real-clusters-early)

Because PostgreSQL's own regression suite only validates single-node SQL behavior, Tenax enforces a nine-layer verification pyramid where **DST and PBT run on every push**:

| Layer | What It Proves | Tooling & Phase |
|---|---|---|
| 1. **Algebraic, Codec & Wire PBT** | Key/row codec order preservation, chunking, `@budget` zero-alloc/zero-copy, hash/equality coherence (`a = b ⇒ hash(a) == hash(b)`), ICU sort keys, PG wire & FDB 8.0 RPC framing, text-vs-binary round-trips. Also scripted exchanges of protocol messages, [the order of values](../testkit/README.md#sort-order), and [five real drivers](../testkit/README.md#real-drivers), all judged by PostgreSQL 18. | `std.Tape` shrinking + `bt1_` replay tokens (Ph. 1+) |
| 2. **Stateful Conformance & Model PBT** | `SimKvStore` ↔ real FDB 8.0 equivalence; `tenax-fdb-wire` ↔ `tenax-fdb-ffi` equivalence; `tenax-txn` + write buffer ↔ naive reference DB. | `std.Tape` stateful command generators (Ph. 1+; Ph. 2 M10) |
| 3. **Finite-State Model Checking** | Exhaustive state-space verification of wire sessions, the marker-vs-GC protocol, sequence epochs, and the F1 online DDL state machine. | Blood `pkg/verify` (Ph. 1+) |
| 4. **Metamorphic Planner PBT** | Physical plan choice never alters results (`SeqScan ≡ IndexScan ≡ IndexOnlyScan ≡ HashSaltedScan ≡ CostPlan`), plus SQLancer TLP & NoREC properties. | `std.Tape` schema/query generator (Ph. 1 M5+) |
| 5. **PostgreSQL Regression Suite** | Exact SQL/type/error compatibility against frozen PG 18 expected output. | `tenax-testkit` + live PG 18 oracle (Ph. 1 Tier A; Ph. 3 Tier B) |
| 6. **Shrunk Differential Fuzzing** | Unseen randomly generated SQL queries compared live against PG 18 oracle and shrunk to minimal reproducers. | `std.Tape` SQL generator + PG 18 oracle (Ph. 1+) |
| 7. **Blood Multi-Node DST** | Strict serializability across 3–5 stateless SQL nodes, `commit_unknown_result` vs. GC watermark races, DDL/sequence fencing, F1 online DDL, `tenax-fdb-wire` TCP resets, GIN backfill, and `PL/pgSQL` savepoint recovery under asymmetric partitions, blackholes, clock skew, and crashes. | `Tasks.Deterministic` + `SimClock` + `SimNet` + `SimKvStore` + `std.Tape` fault shrinking + [history checker](#the-history-checker) (Ph. 1+ mandatory gate) |
| 8. **Real-Cluster Jepsen Chaos** | Real TCP/FDB 8.0 cluster behavior under minority/majority coordinator splits, asymmetric SQL↔FDB partitions, packet blackholes, mid-commit disconnects, process kills/pauses, and live storage rebalancing. | Docker Compose / K8s + `iptables`/`tc` fault harness (Ph. 1 M4+; Ph. 2 M10; Ph. 3 soak) |
| 9. **Full-Stack `fdbserver` 8.0 Buggify & App Suites** | End-to-end Tenax workloads inside `fdbserver` 8.0's C++20 simulator, plus TPC-C, `pgbench`, Django, SQLAlchemy, and unmodified open-source apps. | `fdbserver` 8.0 simulator bridge (Ph. 2 M10+) + app suites (Ph. 1 M7+) |

### The history checker

Records: [ADR-0051](decisions/0051-replay-commits.md), [ADR-0068](decisions/0068-replay-sql-histories-on-postgresql.md)

Checkers such as Elle have to work out the order of transactions from what clients saw. Tenax does not: FoundationDB stamps every commit, and the versionstamps have one order. The commit version alone is not enough, because several transactions can share one. After a simulated run, the package `tenax-history` takes a plain record of it and replays the transactions that landed in that order on a naive in-memory reference database. It does not know who ran them, so every simulation can use it. A transaction *landed* if the store applied its commit, whatever the client was told.

`check` lists every broken rule, not only the first:

| Rule | What must hold |
|---|---|
| `PlaceInOrder` | What a transaction that landed has read is what the model holds just before its landing, together with its own earlier writes and savepoints. |
| `ReadVersion` | What any other transaction has read is what the model holds at its read version, never in the middle of commits that share a version. No transaction, also none that landed, ends before a landing at or below its read version: the store could not have given out that version yet. |
| `ExactlyOnce` | A commit that the client was told about landed exactly once, one that ended with `08007` once or not at all, and any other never. A transaction that sent nothing has no write left. Each landing belongs to somebody and has its own stamp. |
| `RealTime` | If a transaction ended before another began, the later one has no older read version. If the first was told that it committed, the later one has a version that includes this commit, and lands after it. This holds even if the later one read nothing that differs. |
| `WholeDatabase` | At the end the store holds the same rows as the model, also those that nobody mentioned. |
| `Cause` | A rare outcome has a cause in the same run (below). |
| `Survivor` | Each session that must survive has read, written and committed in one transaction after the faults had stopped. |

**Causes.** The store saying that there was a conflict is no cause: a store that refuses for no reason would pass.

| Outcome | What explains it |
|---|---|
| `40001`, or a renewal that was refused | Another transaction wrote a key that this one had read or scanned, and landed above its version before it ended. A read that was rolled back counts, a write that was rolled back does not. Or the snapshot expired, or the plan of faults made the conflict up. For a commit that was sent, a sweep of the markers explains it too. |
| A commit that was fenced | The store left the end of a commit open. |
| `08007` | The store left the end of a commit open, and settling it was hindered: by more trouble, or by a sweep. |
| Any other error | The store left the end of a commit open, said that the snapshot is too old, or failed. |

**What the record must hold** (`History`):

* **Steps** in their order, with what the transaction was given. Reads and scans see its own earlier writes. Steps that were rolled back stay in the list. A scan covers `low <= key < high`, has its rows in the order in which they were given, and names only the part of the range that was really covered.
* **Savepoints** have numbers that grow within a transaction. `RollBackTo` keeps its savepoint, `Release` forgets it and all later ones.
* **Times** come from one clock that all servers share. A transaction ends when the client is told.
* **`version`** is the read version at the end, because a renewal moves it. A transaction that never took one has none, and then it cannot have read anything.
* **`sent`** names every store transaction that was sent to commit this one, but not those that only settle an unknown commit.
* **`met`** is what the store really did to the transaction. It must be noted beneath the code under test.
* **`upkeep` and `sweeps`** are the store transactions of the system itself. They may land, but must not touch rows.

`Campaign` adds up many runs. It fails if a run had a problem, if a goal was never reached, if a run names a goal that the campaign does not have, or if there was no run at all.

Numbers from sequences are left out of the comparison, because they do [not follow the order of transactions](transactions.md#sequences).

#### Records without versionstamps

An SQL client does not learn the versionstamp of its commit. For its record `check_traces` works out the order as Elle does, from the values alone. This needs a workload in which every written value is unique and every transaction reads a key before it writes it, as the errands do.

* Whoever read a value comes after its writer, and before the writer of the next value. If one transaction ended before another began, it comes first. If these rules form a circle, no strict order fits, and the circle is shown.
* An acknowledged write must be read by a later one or be there at the end. A value that nobody wrote, or that a failed transaction wrote, is a problem.
* A transaction whose end is unknown counts as landed exactly if somebody saw one of its values.

**SQL that the reference database cannot run** is judged by PostgreSQL. Several sessions send generated SQL to native Tenax nodes on a real FoundationDB. A wrapper around `KvStore` notes the versionstamp of every commit and the read version of every transaction, and can cause faults. The server has no switch for this. Afterwards PostgreSQL 18 runs the transactions one at a time:

* Committed ones in the order of their stamps. One that only read, or that failed at `COMMIT`, takes the place of its last read version and is rolled back.
* Every statement is repeated, also failed ones and savepoints. Result, command tag and SQLSTATE of each must agree, rows without `ORDER BY` as a multiset.
* At the end every table agrees.
* Not compared: numbers from sequences, times, and the question which transaction failed with `40001`. Whether an `08007` committed is looked up by its marker.
* The generator lets one session write into a range, also an empty one, that another open transaction has just searched, and commit first. Otherwise a missing conflict range is never noticed.

### Generated SQL

* **Sequences, not only queries.** A case creates tables, changes them with data in between, writes and reads, and is compared with PostgreSQL after each statement. The tape decides whether it runs in a transaction, with savepoints and failing statements, as plain text or as prepared statements with parameters.
* **Small cases.** Mostly one table, up to five rows, up to four statements in up to three transactions, and shallow expressions. Often: subqueries, outer joins, `DISTINCT`, grouping, mixed number types, `NULL`, empty tables, and a schema change that is used in the same transaction.
* **Answers must be unique.** Rows are compared as a multiset unless the query orders them completely. `LIMIT` appears only with a complete order. Sums of `float` are compared with a tolerance. Nothing depends on the time or on a sequence.
* **Only one side fails?** SQL does not fix which parts of an expression are computed, so one side may skip an error. Each part is run alone on both. If the parts agree, the case is set aside and *counted*. A rising count is a warning. If only Tenax fails, the case is set aside only when Tenax's [plain plan](execution.md#expressions-that-can-fail) fails too. Otherwise the planner caused the error, and that is a bug.
* **Fixed cases for errors.** The six queries of [Ye and others, 2026](https://i.cs.hku.hk/~bruno/papers/toplas26.pdf), table 7, that PostgreSQL answers with or without an error, together with a failing branch of `CASE`, `10/0 IS NULL` and `NULL + x/0`, are tests with answers recorded from PostgreSQL 18. They are never set aside.
* **A list says what the generator may use.** It only grows. `0A000` for a listed feature is a failure. Without that rule, a feature that breaks would silently leave the test. Accepted differences are on the list as well, or they hide the new ones.
* **Wrong input too.** Some statements are invalid on purpose. SQLSTATE and message must agree.

## Climbing with agents

Records: [ADR-0076](decisions/0076-climbing-rules.md), [planted bugs](choices.md#planted-bugs)

Agents write most of Tenax, and they work towards whatever is measured. So the measurements must say what to do next, must be hard to fool, and must never slide back.

| Rule | How | From |
|---|---|---|
| **Plant a bug in every change** | Whoever reviews a change of behaviour builds one likely mistake into it by hand. If no test notices, a test is missing. | Milestone 1 |
| **Say what to fix next** | Every run ends with a ranked list. It groups failing statements by cause (the missing feature according to the audit, else the error, else the kind of difference) and says how many statements each cause holds back. A statement that fails only because of an earlier one [counts for the cause of that one](../testkit/README.md#what-to-fix-next). | Milestone 3 |
| **No statement goes backwards** | CI compares single statements, not totals: if a statement that passed on `main` fails now, CI fails. A change that has to give one up names it and the reason, and the owner decides. [Lists in the repository](../testkit/README.md#no-statement-goes-backwards) say what passed, and Git's history shows if a line was taken off. | Milestone 3 |
| **Queries nobody has seen** | In every run of the [deep tests](workflow.md#the-deep-tests), [newly generated queries](../testkit/README.md#queries-nobody-has-seen) run against Tenax and PostgreSQL. A feature that Tenax learns adds its own piece to the generator. Every run shows this rate and those of the suites, in the scoreboards of two jobs. If the suites improve and this does not, the engine is being fitted to the tests. Every failure is shrunk to a small task. | Milestone 3 |
| **Count work, not time** | For a fixed set of statements, CI counts trips to FoundationDB, and keys and bytes read and written. It fails if a count rises without a reason given in the change. Times on shared CI machines vary too much for this. The [counts](../testkit/README.md#counted-work) come from the simulated store, where they are the same in every run. | Milestone 3 |
| **Check the data after every test** | One checker compares every index with its table, looks for broken unique keys, foreign keys and `CHECK` constraints, and checks that the catalog agrees with itself. It runs after each regression file, simulation and cluster test. | Milestone 5 |
| **Replay real applications** | Statements recorded from real applications run against Tenax and PostgreSQL, long before the applications themselves can. | Milestone 5 |
| **Break the code on purpose** | A tool makes small changes to the engine and runs the tests. A change that no test notices shows code that is not really tested. | Milestone 6 |

**What the data checker must be fed.** It only finds damage that some test causes. These cases damaged real indexes in YugabyteDB or are likely to, so the generators draw them often, in new sessions and in used ones, because a cache may be the cause:

* changing the primary key of a row that has `NULL` in a unique index, twice;
* changing only an `INCLUDE` column;
* `ON CONFLICT DO UPDATE` with partial and expression indexes;
* one statement that moves several rows into or out of a partial index;
* keys of very different lengths in one batch;
* rows that were stored in several pieces and become small again.

## Sources

* PostgreSQL 18 Regression Tests: https://www.postgresql.org/docs/18/regress-run.html
* Review of AI-Built Postgres Ports & Regression Suite Traps: https://blog.vonng.com/en/ai/rewrite-pg-in-rust/index.md
