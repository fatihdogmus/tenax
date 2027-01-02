# tenax-testkit

Measures how close a server is to PostgreSQL 18.6, by running PostgreSQL's own regression tests
against it. It also runs tests of overlapping transactions: PostgreSQL's isolation tests and the
[Hermitage](hermitage/README.md) scenarios. [Wire scripts](#wire-scripts) test the protocol, message by message,
[real drivers](#real-drivers) test it as applications use it, and [recorded applications](#recorded-applications)
replay the traffic of Gitea and Keycloak.

## Set up

You need Linux on x86-64 (arm64 has [a workflow of its own](../docs/workflow.md#ci)), [Blood](https://github.com/anomalyco/blood) 0.0.30, Clang 16 or newer, `make`,
`curl`, `diff`, `setpriv` (in util-linux) and Docker with Compose. Run everything from the root of the repository.

1. Build `libpg_query` once, as [pkg/parser-ffi/README.md](../pkg/parser-ffi/README.md) says.
2. Download FoundationDB's client once, as [pkg/fdb-ffi/README.md](../pkg/fdb-ffi/README.md#the-library) says.
3. Download FoundationDB's server once. Run this in `testkit/`:

   ```sh
   curl --fail --location --remote-name-all \
     "https://github.com/apple/foundationdb/releases/download/8.0.1/fdbserver.$(uname -m)" \
     "https://github.com/apple/foundationdb/releases/download/8.0.1/fdbcli.$(uname -m)"
   sha256sum --check --ignore-missing foundationdb.sha256
   mkdir -p foundationdb
   mv "fdbserver.$(uname -m)" foundationdb/fdbserver
   mv "fdbcli.$(uname -m)" foundationdb/fdbcli
   chmod +x foundationdb/fdbserver foundationdb/fdbcli
   ```

   Git ignores the result. Only `testkit` uses it: Tenax [never ships FoundationDB's server](../docs/decisions/0078-deployed-and-scaled-separately.md).
4. Download the Blood packages in `package.lock`: `blood pkg fetch`
5. Build the runner: `blood build testkit.main -o testkit/out/testkit`
6. Build the image of PostgreSQL and psql: `docker compose build oracle`. Do it again after a change in `testkit/oracle/`,
   `third_party/postgres-regress/` or `third_party/postgres-isolation/`

## PostgreSQL

The commands that ask PostgreSQL bring their own: each run starts PostgreSQL and psql from `compose.yaml` as the project `tenax-oracle-<process number>`,
on a free port, and removes both at the end with all their data. So you start nothing first, and several runs can go at the same time, also from several
checkouts. If a run was killed or crashed, the next one removes what it left. If a run fails, the log of its PostgreSQL is in `testkit/out/oracle.log`.

To use a server that is already running, give its `--port`, and `--host` if it is on another computer. `run` takes the container with psql instead. Runs on
one server disturb each other, because their databases have the same names. To keep a server open for statements of your own:

```
docker compose up --detach --wait oracle psql
testkit/out/testkit order --port 15418
testkit/out/testkit run --container tenax-psql-1 test_setup boolean
docker compose down --volumes
```

PostgreSQL trusts every user, except `scram_user` and `scram_nobody`, which must prove a password with SCRAM. `scram_user` has the password
`correct horse`, `scram_nobody` does not exist. `oracle/scram.sh` sets this up when the database cluster is created.
The script stores a fixed verifier, so that salt and keys are the same in every copy of the oracle, and puts its lines at the top of `pg_hba.conf`, because the first line that matches a connection decides.

## A cluster for Tenax

The program `tenax` needs a running FoundationDB cluster. The commands that start it (`run --tenax`, `wire --tenax`, `passwords --tenax`, `drivers --tenax`,
`timeouts --tenax`, `queries`, `replay`, `replay-app`, `load`, `cluster` and `locks`) bring their own: each run starts one `fdbserver` from step 3 on a free port of `127.0.0.1`, with an empty database, and stops it
at the end.
So you start nothing first, and several runs can go at the same time. At the end a run prints how long the start took and how much memory `fdbserver` used.

With `--cluster-file FILE` they use a cluster that is already running, and start none. For the three processes of `compose.yaml`, start them with
`docker compose up --detach --wait fdb-1 fdb-2 fdb-3` and write this line into the file:

```
tenax:tenax@127.0.0.1:4550,127.0.0.1:4551,127.0.0.1:4552
```

`store` and `txn` always use such a cluster, never one of their own.

## Run

| Command | What it does |
|---|---|
| `testkit/out/testkit run` | Runs every test, one at a time |
| `testkit/out/testkit run --parallel` | Runs the tests in groups, as PostgreSQL does |
| `testkit/out/testkit run test_setup boolean` | Runs only these. Most tests need `test_setup` first |
| `testkit/out/testkit run --suite isolation` | Runs PostgreSQL's isolation tests instead |
| `testkit/out/testkit run --suite hermitage` | Runs the Hermitage scenarios, and the [serial-order check](#the-serial-order-check) |
| `testkit/out/testkit run --suite adapted` | The same for the isolation tests that were adapted for Tenax, in `isolation/` |
| `testkit/out/testkit run --suite borrowed` | Runs the [scenarios borrowed from other databases](../docs/testing.md#borrowed-scenarios) |
| `testkit/out/testkit run --tenax PROGRAM` | Runs the regression tests [against Tenax](#the-regression-tests-against-tenax), or with `--suite borrowed` those scenarios |
| `testkit/out/testkit run --suite hermitage --tenax PROGRAM` | Runs an isolation suite [against Tenax](#the-stricter-rule-for-tenax): `isolation`, `hermitage` or `adapted` |
| `testkit/out/testkit run --tenax testkit/out/testkit --smallest-sizes` | Runs the tests again [under other settings](#the-same-tests-under-other-settings): the smallest sizes, or `--retry-once` |
| `testkit/out/testkit self-test` | Shows that the runner fails when it must |
| `testkit/out/testkit check-vendored` | Checks that no vendored test was changed, added or deleted |
| `testkit/out/testkit check-history` | Checks that [no passed statement was taken off its list](#no-statement-goes-backwards) |
| `testkit/out/testkit audit` | Lists the features each test needs, in `docs/audit/regression-features.md` |
| `testkit/out/testkit audit join` | Shows them for one test, with line numbers |
| `testkit/out/testkit audit-log FILE` | Lists the features the statements in a PostgreSQL log need |
| `testkit/out/testkit settings-table` | Writes the settings table of PostgreSQL 18.6 into `pkg/settings/table.blood` |
| `testkit/out/testkit zone-abbreviations` | Writes PostgreSQL 18.6's abbreviations of time zones into `pkg/types/zone/zone_abbreviations.blood` |
| `testkit/out/testkit unicode-tables` | Writes the [tables for SASLprep and Unicode normalization](#unicode-tables) |
| `testkit/out/testkit types` | Checks that Tenax [reads and writes values](#reading-and-writing-values) as PostgreSQL 18.6 does |
| `testkit/out/testkit copy` | Checks that Tenax [reads and writes COPY data](#copy) as PostgreSQL 18.6 does |
| `testkit/out/testkit passwords` | Checks that Tenax hashes [passwords](#passwords) as PostgreSQL 18.6 does |
| `testkit/out/testkit bench --tenax PROGRAM` | Measures Tenax and PostgreSQL 18.6 with [the same statements](../docs/benchmarks/README.md#run-the-benchmarks), and saves each run |
| `testkit/out/testkit bench-cluster --tenax PROGRAM` | Measures clusters of Tenax, CockroachDB, YugabyteDB and PostgreSQL on this machine with [KV, YCSB and single statements](../docs/benchmarks/others/README.md), or TPC-B-like, TPC-C derived, scan and write and sysbench on four servers of Tenax, and saves each run |
| `testkit/out/testkit queries --tenax PROGRAM` | Runs [queries nobody has seen](#queries-nobody-has-seen) on Tenax and PostgreSQL 18.6, and compares the answers |
| `testkit/out/testkit replay --tenax PROGRAM` | Runs [sessions that overlap](#sessions-that-overlap) on Tenax and replays their commits on PostgreSQL 18.6 |
| `testkit/out/testkit replay-app APP` | Replays the [recorded traffic of a real application](#recorded-applications), such as Gitea or Keycloak, on Tenax and PostgreSQL 18.6 |
| `testkit/out/testkit serve` | Serves clients as `tenax serve` does, [names the cause of every conflict](#a-server-for-tests) and can make mistakes on purpose |
| `testkit/out/testkit timeouts --tenax PROGRAM` | Checks that [timeouts](#timeouts) end statements and sessions when PostgreSQL 18.6 does |
| `testkit/out/testkit catalog-data` | Writes the rows of PostgreSQL 18.6's [catalog](#catalog-data) into `pkg/catalog/data/boot_rows.blood` |
| `testkit/out/testkit catalog` | Checks that these [catalog rows](#catalog-data) are those of PostgreSQL 18.6 |
| `testkit/out/testkit cluster --tenax PROGRAM` | Checks cancel requests, rows and long transactions with [two servers on one cluster](#two-servers-on-one-cluster) |
| `testkit/out/testkit locks --tenax PROGRAM` | Checks [advisory locks between three servers](#advisory-locks-between-three-servers) on one cluster |
| `testkit/out/testkit one-address` | Checks that clients are served at [one address](#one-address-for-clients) while servers stop, vanish and join |
| `testkit/out/testkit faults` | Kills, freezes and cuts off processes of a [replicated cluster](#faults-on-a-real-cluster) while clients write, and judges what they were told |

`run` succeeds if every test passes in order-aware mode, or with `--strict` if every byte is the same. To
test another server, use `--host`, `--port` and `--user`; the address is as seen from the `psql`
container, which is [started with a PostgreSQL](#postgresql) unless `--container` names one. It drops and creates the database `regression` on that server, or `isolation_regression` for the
other two suites. For those, the server needs the function `pg_isolation_test_session_is_blocked`, which `isolationtester` calls to
find out who waits, and it must allow 3 prepared transactions.

With `--container`, do not start two of these runs at the same time: they share a directory in that container, and one deletes the files of the other.

A run of the regression tests also counts the [core statements](../docs/testing.md#the-core-statements): in the core files of `tiers.toml`, the statements
that need only Tier A, as the [audit](#why-it-works-this-way) sorts them. So it asks the oracle for the signatures of PostgreSQL's functions, whatever
server it tests. A run of all tests fails if the audit finds another number of core statements than
`core_statements` says. A core statement passes if it passes in order-aware mode. One that was not scored counts as not passed. PostgreSQL itself
misses two for that reason: `create_table` hides them with `\set ECHO none`.

If a run on a server of your own was interrupted, or that server crashed, go on with an empty one. Roles and tablespaces are not part of a
database, so they stay behind and make the next run fail.

The results are in `testkit/out/` (or where `--out` says):

| File | Contents |
|---|---|
| `scoreboard.md` | Pass rates per tier, the tests that failed, the core statements of each core file, and [what to fix next](#what-to-fix-next) |
| `scoreboard.json` | The same for every test, with the lines of each failed statement |
| `regression.diffs` | Expected and actual output side by side, as from `diff` |
| `results/` | What psql or `isolationtester` printed |
| `serial/` | Only for Hermitage: the serial orders that ran on the oracle |

To compare with PostgreSQL's own runner of the isolation tests:

```
docker compose up --detach --wait oracle psql
docker exec --workdir /regress-build tenax-psql-1 /regress-lib/pg_isolation_regress --host=oracle --user=postgres \
  --bindir= --inputdir=/isolation --outputdir=/regress-build/pg_isolation --dbname=isolation_regression \
  --schedule=/isolation/isolation_schedule prepared-transactions prepared-transactions-cic
```

When you are done: `docker compose down --volumes`

### The regression tests against Tenax

```
blood build testkit.main -o testkit/out/testkit
blood build tenax.main -o testkit/out/tenax
testkit/out/testkit run --tenax testkit/out/tenax --out testkit/out/tenax-regress
testkit/out/testkit run --tenax testkit/out/tenax --out testkit/out/tenax-regress test_setup boolean
```

The command starts the program on a free port of `127.0.0.1`, with [a cluster of its own](#a-cluster-for-tenax), and psql in a container of its own on
this computer's network. The oracle is only asked for the signatures: no test runs on it. The program
starts with `--login trust`, the databases `regression`, `postgres` and `template1`, the superuser `postgres`, the version of PostgreSQL 18.6 and the
settings that `pg_regress` gives its database. The runner does not drop or create the database, because Tenax cannot.

The tests run one at a time, because Tenax does not wait for locks but reports `40001`, so the results of tests at the
same time would depend on timing. So `--parallel`, `--host`, `--port` and `--user` are refused. The isolation suites have
[a rule of their own](#the-stricter-rule-for-tenax).

The command does not ask that every test passes. It fails if a [statement goes backwards](#no-statement-goes-backwards), or if the program does not end
with exit code 0 after `SIGTERM`. A run of a few tests is good for a quick look, but it can name statements that fail only because the tests before
them did not run.

After every test file, `run --tenax` checks the data of the database with the data checker and prints each new finding as `DAMAGED DATA after <test>: <line>` or `INCOMPLETE DATA CHECK after <test>: <line>`.
Damage fails the run with exit code 1, an incomplete check with exit code 2, and `--record` writes nothing on either; another failure keeps its own exit code, a finding already seen after an earlier file is not printed again, and every incomplete check is counted.
The check runs while the next file runs, and that file starts only once the check has its view of the data. A check that fails for a passing reason is tried again and may then see a later state, so the checker's last line gives the counts of data checks, repeats, incomplete checks, tables checked, empty tables and problems.

### The same tests under other settings

[The answers must stay the same](../docs/testing.md#the-same-tests-under-other-settings) when Tenax takes another path to them. Only [`testkit serve`](#a-server-for-tests) has these settings:

```
testkit/out/testkit run --tenax testkit/out/testkit --tier-a --smallest-sizes --out testkit/out/tenax-smallest
testkit/out/testkit run --tenax testkit/out/testkit --tier-a --retry-once --out testkit/out/tenax-retry
```

`--tier-a` runs only the tests of Tier A, and those whose tables they need. A statement goes backwards here by the same lists as in the usual run, so
`--record` is refused. `--plans nested-loop` or `--plans plain` runs every statement under that plan rule, as [a server for tests](#a-server-for-tests) says. Without `--tier-a`:

- With the smallest sizes, `subselect` and `join` need `--timeout 3000`, and more than half an hour. On a computer that has too much to do, a statement can
  fail with `transaction_timed_out`, because a [wait ends after ten seconds](../docs/transactions.md#renewing-the-snapshot).
- With `--retry-once`, a retry leaves gaps in a sequence, so statements that show its numbers may differ. `testkit/repeated_numbers.toml` names those statements; `run --tenax` leaves them out, and reports a named one that still passes.

### What to fix next

The scoreboard of the regression tests ends with a list of causes, sorted by how many statements each one holds back. A failing statement counts for

1. every feature above Tier A that it needs, as the audit says,
2. else the statement that aborted its transaction, or that should have made or changed what it uses: it takes over the cause of that statement,
3. else the error that PostgreSQL does not give, without its names and numbers,
4. else the kind of difference, such as other rows or other column headings.

A refusal ("... is not supported yet") always counts for itself. The table of causes explains its columns. The list has gaps:

- Only the first thing that breaks a table is named. The next cause appears when the first one is fixed.
- A file that uses tables of another file, except `test_setup`, shows their absence as a cause of its own.
- Accepted differences in `ledger.toml` are still on the list.

## How it decides

- psql runs with the flags, settings and environment of PostgreSQL's own runner, `pg_regress`.
- A test may have several expected files, as in PostgreSQL. Any of them will do.
- **Strict** means the output is the same byte for byte.
- **Order-aware** also accepts rows in another order, but only in a query without `ORDER BY` at the top,
  in the rows of `COPY table TO`, and in an `EXECUTE` of a prepared query without `ORDER BY` at the top,
  and only if everything else is the same. PostgreSQL's parser says which queries those are. When in
  doubt, the comparison is strict.
- A test always fails if psql fails, is killed or takes too long, even if the output looks right.
- The runner refuses to start if a vendored file is not as PostgreSQL released it.
- `ledger.toml` lists differences the owner has accepted. They are counted and shown, but still count as
  failures.

An isolation test is a *spec*: a few sessions with named steps, and *permutations*, the orders in which the steps run. PostgreSQL's own
`isolationtester` runs it and prints what each step returned and which steps had to wait. For these suites:

- The scoreboard counts permutations instead of statements.
- The comparison is always strict.
- There are no tiers. The suites are not part of the 233 regression tests and have scoreboards of their own.

### The serial-order check

PostgreSQL's text shows which transactions waited, so a correct server that never waits cannot print the same. This check asks a
question that fits such a server too: **could the transactions have run one after the other?**

1. It takes the transactions that committed.
2. It runs them on the oracle, in every order, one after the other.
3. If in one of these orders every read and the final rows are the same as before, the answer is `serial`. If not, it is `anomaly`.

A transaction may fail with a conflict, but if none commits, the answer is `nothing committed`, which is never a success. Anything else, such as
another error or a step that did not run, is a `problem`. `serial_orders.toml` says which answers are not `serial`, for a whole level or as a list with
one answer for each of its permutations; `run` fails if an answer differs from it.

The list describes PostgreSQL. Tenax must get `serial` at every level, because all its levels are strictly serializable.

What the check cannot see:

- A stale read. A server may return old rows, as long as some order explains them.
- A needless conflict, as long as one transaction commits.
- How many rows a statement changed, because `isolationtester` does not print it. Add `RETURNING` to a step where it matters.
- The SQLSTATE, which `isolationtester` does not print. It goes by the message, `could not serialize access`.

### The stricter rule for Tenax

```
testkit/out/testkit run --suite hermitage --tenax testkit/out/tenax --out testkit/out/tenax-hermitage
testkit/out/testkit run --suite adapted --tenax testkit/out/tenax --out testkit/out/tenax-adapted
testkit/out/testkit run --suite isolation --tenax testkit/out/tenax --out testkit/out/tenax-isolation
```

For Tenax only one order counts, [that of the commits](../docs/decisions/0060-judge-tenax-by-commit-order.md). In `hermitage` and `adapted` every permutation must be
`serial` by this rule, and PostgreSQL's text does not matter:

1. A transaction that wrote stands at its `COMMIT`. One that only read, rolled back or failed with another error than a conflict stands at its first
   statement. `SET`, `SHOW` and `SAVEPOINT` do not count as one, because they do not begin the [view of the data](../docs/transactions.md#isolation-and-the-view-of-the-data). A single statement stands at its own step.
2. The oracle runs exactly this order. Every read, every error and the final rows must be the same.
3. PostgreSQL says who wrote: before each `COMMIT` it is asked for `pg_current_xact_id_if_assigned()`. Where both places are possible, both orders
   run, and only one that agrees with PostgreSQL's own answer counts.
4. Every conflict needs a reason: after the first statement of the failed transaction and before the failure, another session has committed a write.
   Otherwise the answer is `needless conflict`.
5. A transaction that wrote and used an object which another session's committed schema change altered in the meantime must have failed with a conflict;
   otherwise the answer is `schema change missed`. For each schema-changing spec, `schema_changes.toml` says which step changes or uses which object. `lock-table` uses the same rule
   for table locks: its `LOCK TABLE` counts as a change of the writes of the table.

`isolation` is different: the specs in `tenax_isolation.toml` must print PostgreSQL's text byte for byte. The list also says what the others wait for.

What this rule cannot see:

- A conflict with a write that has nothing to do with the failed transaction.
- A transaction that lives for seconds and [renews its snapshot](../docs/transactions.md#renewing-the-snapshot). If it only reads, a right answer can look like an anomaly.
- PostgreSQL also counts some locks as a write, Tenax does not: `FOR SHARE`, `FOR KEY SHARE`, and `ON CONFLICT DO UPDATE ... WHERE` without a match. So a transaction
  with one of these may stand at either place, also if it wrote. A stale read passes there if the other place explains it.
- Writes inside a function that a `SELECT` calls. Such a transaction counts as one that only read.

With `--tenax testkit/out/testkit`, which is [a server for tests](#a-server-for-tests), these suites can check more:

- `--causes`: FoundationDB names what each conflict hit. The run fails if clients saw more conflicts than were named, if no commit explains one, or if there
  was no conflict at all.
- `--mistake stale-read`, `needless-conflict`, `lost-range` or `lost-schema-range` (with `--suite adapted`): the server makes this mistake on purpose,
  and the run succeeds only if the rule finds it.

## No statement goes backwards

`testkit/passed/<test>.txt` lists the statements of a regression test that have passed: on each line, the number of the line where
a statement starts in PostgreSQL's script. A statement on a list must go on passing, also if other statements begin to pass.

`run --tenax` compares each statement with the lists. When statements begin to pass that are not listed, it fails too, because nothing protects
them yet. `--record` in a run of all tests adds them, and only adds lines. CI does that for you: when its job "Regression tests" finds new ones, the artifact
`scoreboard-regression` holds `tenax-regress/passed.patch`. Apply it with `git apply`, and commit the lists with your change. Two changes that add lines to
the same list merge without a conflict.

Some statements pass by accident: a query that should find no rows also finds none if the `INSERT` before it was refused. Such a statement is not put
on a list, because later progress could make it fail. It counts as an accident if something it uses is broken and its answer has only what missing data
would give too: no output, no rows, only empty cells, `0`, `t` or `f`, or an error that something does not exist. A statement that is already on a
list stays there.

Never take a line off a list. If a change has to give a statement up, add an entry to `testkit/given_up.toml`, which only the
project's owner approves. The line stays on its list. When the statement passes again, remove the entry.

Some statements have several right answers. Rows of a table without a key come in a random order, so if several of them cause an error, the first
one decides which error it is. The entry of such a statement names the others as `other_answers`. Then the statement may give PostgreSQL's
answer or one of these, and any other still fails the run.

If there are too many right answers to list, the entry says `varies = true` instead. Then the statement is not checked at all: it may pass or fail,
and `--record` never puts it on a list. So use `other_answers` wherever the answers can be listed.

`testkit/waiting.toml` lists the [core statements](../docs/testing.md#the-core-statements) that do not pass yet. An entry names the milestone in
`docs/plan/` that brings what the statement needs, or none if it will never pass. `files` at the top names the covered tests. To cover another core
test, add its name there. `run --tenax` fails if a core statement of a covered test fails without an entry, or if a listed one passes. No entry is
needed, or allowed, for a statement that only fails because an earlier one outside Tier A did, or that `given_up.toml` names. Only a run of all tests
checks this, because a statement may depend on a test that did not run.

`check-history` fails if a list has ever held a line, in any commit before the current one or in it, that it does not hold now.
So a line that was taken off stays visible. It also fails if [counted work](#counted-work) rose without a new reason. It needs Git and the whole
history, so it fails in a shallow clone.

## Wire scripts

`psql` cannot send every message of PostgreSQL's protocol, nor show every field of a reply. A wire script can: it says which messages to
send, and holds the replies that PostgreSQL 18.6 gave.

```
login a
> Parse name="s" query="SELECT $1::text"
> Bind statement="s" parameters=["x\ty"]
> Execute
> Sync
< ParseComplete
< BindComplete
< DataRow values=["x\ty"]
< CommandComplete tag="SELECT 1"
< ReadyForQuery status="I"
```

| Command | What it does |
|---|---|
| `testkit/out/testkit wire` | Runs every script against PostgreSQL |
| `testkit/out/testkit wire simple copy` | Runs only these |
| `testkit/out/testkit wire --host HOST --port PORT --user USER` | Runs them against another server. The address is as seen from this computer |
| `testkit/out/testkit record-wire testkit/wire/cancel.wire` | Writes the replies into a script. Only PostgreSQL 18.6 may answer |
| `testkit/out/testkit session-scripts` | Writes the scripts of the [session model](#scripts-from-the-session-model), without replies |

A run drops and creates the database `wire` before each script. The results are in
`testkit/out/wire/`: the two scoreboards, which count steps, and `wire.diffs` with the first wrong reply of each script.

The scripts are in two places:

- `third_party/cockroach-wire/`: 39 of the 43 scripts of [CockroachDB v23.2.15](../docs/choices.md#code-from-cockroachdb), rewritten in this format, without the parts that only
  CockroachDB has. They are frozen like the other vendored tests.
- `testkit/wire/`: our own, for the start of a connection, logins with a password, settings, queries over constants and on catalog tables
  (`catalog_tables.wire`, `catalog_index_conditions.wire`), untyped literals (`untyped_literals.wire`), constants that fail (`failing_constants.wire`), tables made over SQL (`tables_from_sql.wire`, `portals_in_use.wire`, `failed_portals.wire`, `first_statement.wire`, `remade_tables.wire`), text parameters of writes (`text_parameters.wire`), looked-up writes, locks and subqueries (`looked_up_writes.wire`, `looked_up_rows.wire`), names of relations moved into `pg_catalog` (`names_in_pg_catalog.wire`), volatile calls seen through nextval (`drawn_numbers.wire`), json and jsonb values (`json_values.wire`), what real drivers send (`drivers.wire`), hostile input, cancel requests, large replies, messages in the middle of `COPY`, long names, the order of errors, pipelines, the errors of `EXPLAIN` (`explain_errors.wire`), and the
  [session model](#scripts-from-the-session-model).

**To write a script,** write everything except the lines that start with `<`, and run `record-wire`. Read what it recorded before you
commit it. Never write or change a reply by hand.

### Scripts against Tenax

`blood test` plays every script through Tenax's own `Connection`, in memory and without a socket (`tenax_wire_tests.blood`). `silence` and `pg_sleep` take no
time there. `tenax_wire.toml` lists the scripts that do not pass completely yet, each with the number of steps that pass and the reason. The test fails if

- a script that is not listed fails,
- a listed script passes more or fewer steps than the list says, or passes completely (with `varies = true`, for rows in a random order, only fewer),
- a listed script does not exist, or has no reason or no milestone.

So after a change that makes more steps pass, take the new number from the failure and write it into the list, or remove the entry.

`wire --tenax` replays the same scripts against the real `tenax` program, over sockets:

```
blood build testkit.main -o testkit/out/testkit
blood build tenax.main -o testkit/out/tenax
testkit/out/testkit wire --tenax testkit/out/tenax --out testkit/out/wire-tenax
testkit/out/testkit wire --tenax testkit/out/tenax --out testkit/out/wire-tenax simple copy
```

The command starts the program on a free port of `127.0.0.1`, with [a cluster of its own](#a-cluster-for-tenax), and stops both at the end. It needs no PostgreSQL.
It starts the program with `--login trust`, the databases `wire`, `postgres` and `template1`, and the version and time zone of the
PostgreSQL that recorded the scripts. Tenax cannot drop a database yet, so the schema `public` is dropped and created before each script instead. The users file has:

- `postgres`, a superuser without a password,
- `scram_user`, with the same verifier as the test, and
- `scram_nobody`, with a random verifier, so no password fits.

It compares the number of passing steps of each script with `tenax_wire.toml`, by the same rules as the test. It fails if anything differs, better
or worse, or if the program does not end with exit code 0 after `SIGTERM`. With script names, only those scripts and their entries count.

### Scripts from the session model

The session model (`session_model*.blood`) says what a server answers to each message in each state. It has several small models. The files
`testkit/wire/session_*.wire` take every step of them, so that PostgreSQL can judge the model:

| Files | Steps | Tables |
|---|---|---|
| `session_strings`, `session_blocks`, `session_statements`, `session_portals`, `session_portal_kinds`, `session_savepoints`, `session_savepoint_messages`, `session_savepoint_portals`, `session_savepoint_commands` | All that need no table | None |
| `session_strings_deferred`, `session_blocks_deferred`, `session_savepoints_deferred` | The rest: those with an `INSERT` that breaks a deferred foreign key, or after one in the same transaction | Two, created by the first two steps |

One step of the models is in no file, because PostgreSQL [loses a commit](../docs/postgres-compatibility.md#the-session) there. The files have more steps than that, because the way to a new step often repeats old ones.

A test compares every recorded reply with the model's. Never edit these files by hand. After you change the model, write and record them again:

1. `blood build testkit.main -o testkit/out/testkit`
2. `testkit/out/testkit session-scripts`
3. `testkit/out/testkit record-wire testkit/wire/session_*.wire`
4. `blood test`. The first reply that differs from the model's is shown with its file, line and messages.

Recording them all takes more than an hour: at least half a second for each step, and five seconds for a step with a `Query` or `FunctionCall` that the
server skips after an error. Replaying them takes a few seconds.

### The format

| Line | Meaning |
|---|---|
| `# text` | A comment |
| `login NAME` | Opens a connection and logs in with protocol 3.0 to the database `wire`. The replies to the login are not part of the script |
| `connect NAME` | Opens a connection and sends nothing, for scripts that test the login itself |
| `on NAME` | The next lines belong to this connection, which is already open |
| `> Message field=value ...` | A message to send |
| `> ScramProof password="..."` | The last message of a SCRAM login: a `SASLResponse` that proves this password |
| `< Message field=value ...` | A reply |
| `< silence` | The server sent nothing for half a second |
| `< closed` | The server closed the connection |

A **step** is a group of `>` lines and the `<` lines after them. Its messages go out in one write. An empty line, a comment, or a line that changes
the connection ends it. A step without `>` lines reads what a connection still has to say, for example after another one cancelled
its statement. Write `on a` and `< silence` there, and the recorder replaces the second line.

Values are numbers, `null`, bytes in quotes, lists like `[1, 2]`, and records like `{name="a" table=0}` in lists. In quotes, `\"`, `\\`, `\n`,
`\r` and `\t` have their usual meaning, and `\x00` is one byte. A field that is left out of a sent message is `""`, `0` or `[]`.
`> Raw bytes="..."` sends exactly these bytes, for messages that are wrong on purpose. The names of messages are those of
[PostgreSQL's manual](https://www.postgresql.org/docs/18/protocol-message-formats.html), and `wire_message.blood` lists them with their fields.

A field that holds any bytes, such as `bytes`, `data` or `response`, may be written in parts: a list of quoted bytes and names, which are sent one after
the other. So a script can send what only the server knows, also in a wrong message: `> SASLResponse data=["c=biws,r=", $a.nonce_32_bytes, ",p=AAAA"]`.

`ScramProof` needs the two messages before it on the same connection: a first client message of the form `n,,n=,r=abcdefgh`, and the server's first
message. Each is a step of its own, because the proof cannot be computed before the server has answered.

### What is not compared

| Not compared | Instead |
|---|---|
| Process numbers and secret keys | They get a name after their connection, such as `$a.pid` and `$a.secret_4_bytes`. The length of a key is compared. A script can send the names in a `CancelRequest` |
| The nonce and salt in the server's first SCRAM message | Shown as `AuthenticationSASLContinue nonce=$a.nonce_32_bytes salt=$a.salt_24_bytes iterations=4096`. Their lengths and the iteration count are compared, and the nonce must begin with the client's. A message of any other form is shown as `data` |
| The server's signature at the end of a SCRAM login | Shown as `signature=$a.signature_44_bytes`, but only if it is right for the password that `ScramProof` proved. Otherwise it is shown as `data` |
| Object numbers from 16384 on, in `RowDescription`, `ParameterDescription` and behind `with OID` in the message of an error or a notice | They are called `$oid1`, `$oid2` and so on, in the order in which they appear in a script. The same number always gets the same name, so a wrong table is still found. A script can send the names in `types` |
| The fields `file` and `line` of an error or notice | Left out. They are places in PostgreSQL's C code |
| The field `routine` of an error or notice | Left out as well, except `RevalidateCachedQuery`, which [drivers look for](../docs/catalog.md) |
| The replies to `login` | Only that it worked. `startup.wire` compares them with `connect` |
| The order of the rows, if a step is a single `Query` with `FROM` and without `ORDER BY` | The same rows must come, each as often |

Everything else is compared, byte for byte.

## Sort order

`order` checks that Tenax sorts values as PostgreSQL 18.6 does. It finds a mistake that the codec and its own tests share.

```
blood build testkit.main -o testkit/out/testkit
testkit/out/testkit order
testkit/out/testkit order --seed 7 --values 500
```

It draws difficult values with the generator in `pkg/types/draw.blood`: 2,000 for each type and each of the four forms (`ASC` or `DESC`, `NULLS
FIRST` or `LAST`), and 200 lists of 2 to 4 columns. PostgreSQL gets them in the binary format, sorts them, and sends them back. The command then
checks three things:

- PostgreSQL sends back the same bytes. This proves the stored form.
- The key bytes sort the values in PostgreSQL's order, with the same groups of equal values.
- `Value.compare` says the same as PostgreSQL about neighbours and about other pairs.

It prints the first ten differences, with both values in hexadecimal. Then it prints one line for each type and a total. It succeeds only if there
is no difference, every `float4`, `float8`, `numeric`, `bpchar` and `interval` run had equal values with different bytes, and something was
compared. To see a difference again, use the same `--seed` and `--values`.

The command creates the database `tenax_order` (or `--database`) and drops it at the end. It does not drop a database that was there before. If a run
on a [server of your own](#postgresql) was killed or crashed, drop the database yourself before the next run. It connects to the database `postgres` to do
this. The options `--host`, `--port` and `--user` name such a server, as seen from this computer.

## Reading and writing values

`types` checks that Tenax reads and writes values, applies modifiers and reports errors as PostgreSQL 18.6 does.

```
blood build testkit.main -o testkit/out/testkit
testkit/out/testkit types
testkit/out/testkit types --seed 7 --values 500
```

It draws right, nearly right and wrong input with `pkg/types/io/draw_text.blood` and `draw_date_time.blood`, 2,000 values for each type, part and
setting, and gives each one to PostgreSQL and to `pkg/types`:

- **Text in:** a text and a modifier, such as that of `numeric(5,2)`. Dates and times are read with every field order of `DateStyle` and in four
  session time zones, `GMT` and three drawn ones, and intervals with every `IntervalStyle`.
- **Text out:** a value, with every `extra_float_digits` for floats, both forms of `bytea_output` for `bytea`, every `DateStyle` for dates and
  timestamps, in the same four time zones, and every `IntervalStyle` for intervals.
- **Binary in:** bytes as a parameter, or as an element of an array.
- **Fitting:** a value of a type with a modifier cast to one, for strings as an assignment or an explicit cast.
- **Modifiers:** the numbers in parentheses, and how the type is then written.
- **At time zone:** a `timestamp`, `timestamptz` or `timetz` with a drawn zone: a name, an abbreviation, a rule such as `EST5EDT`, or an interval.

It also compares arrays of every one of these types in text and binary form, drawing `--values` cases in all across the settings because each array reaches PostgreSQL as its own binary parameter.

It also compares every time zone that PostgreSQL has, whatever `--values` says:

- **Names of time zones:** for each file, whether it is a zone.
- **Timestamptz in every zone:** the local time and the abbreviation, right before and at each change of the zone, on a grid of days from 1850 to
  2100, and on a wide grid over all years that a timestamp can have.
- **Timestamp at every time zone:** the way back, on the same grids and at the edges and in the middle of each local time that is skipped or happens twice.

Both sides read the same zones: the command copies `/usr/share/zoneinfo` of the PostgreSQL server into `testkit/out/zoneinfo` and reads them there.

Text is read inside one transaction for each type, so that words such as `now` and `today` mean the same on both sides.

Both must give the same bytes or text, or refuse with the same SQLSTATE, message, `DETAIL`, `HINT` and `CONTEXT`. The command prints the first ten differences,
one line for each part, and a total. It succeeds only if there is no difference, and PostgreSQL accepted some input in every part and refused some
wherever it can. To see a difference again, use the same `--seed` and `--values`. Only the current time is not the same again.

It creates the database `tenax_types` (or `--database`) as `order` creates its own.

It cannot see a modifier on binary input, which PostgreSQL applies only in `COPY` and in rows, nor the errors of a function called through the
protocol, nor the warning about a precision above 6. The tests in `pkg/types/io` cover the first and the last.

## COPY

`copy` checks that Tenax reads and writes `COPY` data as PostgreSQL 18.6 does.

```
blood build testkit.main -o testkit/out/testkit
testkit/out/testkit copy
testkit/out/testkit copy --seed 7 --cases 500
```

It draws tables, column lists, options, input bytes, splits, values and binary streams with `pkg/copy/draw.blood`, and
gives each case to PostgreSQL and to `pkg/copy`:

- **Options:** every option name and argument, alone or combined, for `COPY ... FROM STDIN`, `COPY ... TO STDOUT`
  and `COPY (SELECT ...) TO STDOUT`.
- **Text in, CSV in, binary in:** rows after copy, or the error, with notices before it, including `ON_ERROR ignore`
  and `REJECT_LIMIT`.
- **Text out, CSV out, binary out:** the concatenated bytes that `COPY ... TO STDOUT` sends.
- **PostgreSQL's own tests:** `COPY ... FROM STDIN` blocks and `COPY ... TO STDOUT` statements from `copy.sql`,
  `copy2.sql`, `copyselect.sql` and `copyencoding.sql`, run on fresh tables with the column names from those files.
  Statements that need more than the formats, such as `WHERE`, psql variables, programs, other encodings or tables not
  created there, are counted as left out.

Both must give the same error code, message, `DETAIL`, `HINT`, position and context, or none; the same notices with
their context; the same rows or output bytes. The command prints the first ten differences, one line for each part,
the number of PostgreSQL tests left out, and a total. It succeeds only if there is no difference, every part accepted
some input and refused some where it can, and the named goals occurred: cuts inside a character, an escape and a line
end, `ON_ERROR` notices, a missing column after a wrong value, and a header mismatch. To see a difference again, use
the same `--seed` and `--cases`.

It creates the database `tenax_copy` (or `--database`) and drops it at the end.

It cannot see table, trigger or transaction state around `COPY`, nor encodings other than UTF-8, which Tenax refuses with
an error of its own. After a row was
skipped with `ON_ERROR ignore`, PostgreSQL may show a stale column in the context of a later error. The comparison
ignores the context only when Tenax skipped a row, both contexts begin with the same `COPY t, line N`, and
PostgreSQL's goes on with `, column ` where Tenax's does not.

## Passwords

`passwords` checks that Tenax prepares a password with SASLprep and hashes it as PostgreSQL 18.6 does.

```
blood build testkit.main -o testkit/out/testkit
blood build tenax.main -o testkit/out/tenax
testkit/out/testkit passwords --tenax testkit/out/tenax
testkit/out/testkit passwords --seed 7 --passwords 500
testkit/out/testkit passwords --every
```

With `--tenax`, it also starts [a cluster for Tenax](#a-cluster-for-tenax).

It compares NFKC of every code point, of each composite written in parts, of every combining mark next to one mark of every class, and of 5,000 drawn
strings. Then PostgreSQL and Tenax make a verifier of 4,000 drawn passwords with the same salt. With `--every`, which takes minutes, each code point is
also put into three passwords, which show the SASLprep tables that hold it. With `--tenax`, `tenax user` makes five users and `psql` logs in to the
program, with another spelling of each password that SASLprep accepts.

It prints the first ten differences and one line for each part. It succeeds only if there is no difference, every part compared something, and
PostgreSQL normalized some drawn passwords, refused some that NFKC changes and got some that are not UTF-8. To see a difference again, use the same
`--seed` and `--passwords`.

It creates the database `tenax_passwords` (or `--database`) as `order` creates its own. The passwords go to a role that is never committed.

What it cannot see:

- Without `--every`, which runs only in the deep tests, a wrong entry of a SASLprep table is found only if a drawn password holds that code point.
- A mistake that needs a longer or rarer combination than the drawn ones.
- How other clients than `psql` prepare a password.

## Queries nobody has seen

`queries` draws new queries from a seed, runs each on PostgreSQL 18.6 and on Tenax, and compares every reply. If the pass rate of the test suites
rises and this rate does not, Tenax is being fitted to the tests.

```
blood build testkit.main -o testkit/out/testkit
blood build tenax.main -o testkit/out/tenax
testkit/out/testkit queries --tenax testkit/out/tenax
testkit/out/testkit queries --tenax testkit/out/tenax --seed 7 --cases 5000
testkit/out/testkit queries --tenax testkit/out/tenax --cases 50000 --piece comparisons
testkit/out/testkit queries --tenax testkit/out/tenax --replay bt1_...
testkit/out/testkit queries --tenax testkit/out/tenax --plain-tenax testkit/out/testkit
testkit/out/testkit queries --tenax testkit/out/testkit --piece "foreign keys" --cases 10000 --mistake rolled-back-runs
testkit/out/testkit queries --tenax testkit/out/testkit --piece "foreign keys" --cases 10000 --mistake due-forgotten
```

`--mistake rolled-back-runs` and `--mistake due-forgotten` build one of the two mistakes of
[deferred foreign key checks](#a-server-for-tests) into the usual Tenax server only, never the plain
server, and the run succeeds only if a difference is found. They need `--tenax testkit/out/testkit`.

It starts [a cluster for Tenax](#a-cluster-for-tenax). A **case** is a [wire script](#wire-scripts) with one login and a few steps. The same seed and number
always give the same case. All cases run, also after a failure. Then the failures are grouped by the first reply that differs, is missing or is
too much, without its names, numbers and values. Of each of the ten most frequent kinds, the case with the fewest steps and the shortest text is made smaller for up to a minute, as long as it still fails in the same way.
For each kind the command prints the script, what Tenax said, and the command that repeats it.

| File in `testkit/out/queries/` (or `--out`) | Contents |
|---|---|
| `scoreboard.md`, `scoreboard.json` | The share of cases that agree, in all and for each piece, and the cases set aside |
| `failures/<n>.wire` | The small script of each kind, with PostgreSQL's replies |

A step of a case can be marked as one that may skip an error, as in the piece `failing conditions`, whose conditions can fail (`CAST(t AS int4)`, `10 / n`). Its failing parts also run alone on both servers before such queries. When only one server fails a marked step with a class 22 SQLSTATE and the other gives rows, or both fail with the same SQLSTATE on another row, the case is set aside. If only Tenax fails, the command asks a second Tenax with `--plans plain`, on its own database `tenax_queries_plain` (`--plain-tenax`, default `testkit/out/testkit`), and sets the case aside only when its plain plan fails with the same SQLSTATE. Otherwise the failure is `the planner caused an error: <code>`. A case that is set aside counts as agreed and as set aside, and both the board and the printed summary show the number for each piece and in all.

With `--piece` the same cases are drawn, but only those of one piece are asked and counted. Use it to test one topic in depth.

It succeeds only if every case agrees, every piece was drawn and both `tenax` servers ended cleanly. With `--replay` it runs one case and writes no files.
It creates the database `tenax_queries` and drops it at the end, as `order` does with its own.
The tables in `queries/written_tables.blood` are made on both servers before the first case. A case that writes empties them at its end.

`run --tenax PROGRAM --queries testkit/out/queries/scoreboard.json` shows this rate below those of PostgreSQL's tests.

To keep a failure as a wire script, copy it to `testkit/wire/` under a new name and run `record-wire` on it, because the database there has another name.

**To add a piece,** which is a part of SQL that Tenax has learned:

1. Write a function in a new file `queries/piece_<name>.blood`. It draws from the tape and calls `drawn.add` once for each statement.
2. Add one line to `query_pieces`, with a name and a weight.

- Draw the kind first and then the value. Choice 0 is the simplest, so that a failure can shrink.
- After each element of a list, call `t.mark`, so that shrinking can remove it at once.
- At most one part of a statement may fail, or several that contain each other, such as `(1 / 0) + 1`. PostgreSQL does not promise which of two separate errors it reports.
- Set `is_free` if PostgreSQL does not promise the order of the rows. Compute nothing over such rows that can fail.
- Never remove a piece because Tenax fails it.

What is not compared:

- The order of rows from a table. The same rows must come, each as often.
- What [wire scripts do not compare](#what-is-not-compared) either.
- One warning of PostgreSQL about itself: `snapshot 0x... still active`. PostgreSQL 18.6 sends it at the end of a
  transaction when a statement failed in a savepoint that had an unfinished portal. It holds an address in PostgreSQL's
  memory, so no server can send the same. If Tenax sends it, it counts as a difference. The command prints how often it
  was left out.
- What differs on purpose, such as `version()` and some catalog tables. It is never drawn. `query_exclusions.blood` lists it with the reasons, and
  the command prints how many entries it has.

What it cannot see:

- A feature that no piece draws. A new feature counts only when it has a piece.
- Two mistakes of the same kind, such as two different wrong values. The second one shows up when the first is fixed.
- Sessions that overlap, cancelled statements and large results.
- How long a query takes, unless it needs more than ten seconds.

## Sessions that overlap

`replay` sends generated SQL from several sessions to Tenax at the same time, and PostgreSQL 18.6 then runs the committed
transactions one after the other in the order of their commits.

```
blood build testkit.main -o testkit/out/testkit
blood build tenax.main -o testkit/out/tenax
testkit/out/testkit replay --tenax testkit/out/tenax
testkit/out/testkit replay --tenax testkit/out/tenax --seed 7 --cases 5000
```

It starts [a cluster for Tenax](#a-cluster-for-tenax). A **case** creates one to three small tables with an `int4` primary key and a few more columns, zero to five first rows, and two to four sessions with one to three transactions of one to four statements. About a third of the transactions are single statements without `BEGIN`; the others end with `COMMIT` or `ROLLBACK` and may use `SAVEPOINT`, `ROLLBACK TO` and `RELEASE`. The statements read, write, join, lock (`FOR UPDATE` and `FOR SHARE`) and fail on purpose with `23505`, `23502` or `22012`, and values come from a small set so that sessions often meet on one key. Half of the cases have constraints instead, with two or three tables and two or three sessions: a second `UNIQUE` column and a unique expression or partial index, foreign keys with every action, a table that references itself, several foreign keys on one child, `ON CONFLICT DO NOTHING` and `DO UPDATE`, multi-row writes, several writes in one `WITH`, and sessions that meet on a parent row, a child row or a unique value. A foreign key may be `DEFERRABLE` or `INITIALLY DEFERRED`, and blocks use `SET CONSTRAINTS`, by name or for `ALL`, and savepoints at any place. Some blocks put a check off and then repair it, leave it unrepaired, run it early, or roll back what brought it about. These statements are drawn so that PostgreSQL and Tenax cannot fail one for two different reasons. The same seed and number always draw the same case and the same order of turns: one statement is sent and answered before the next.

Because the steps run one at a time, the order in which `COMMIT`s and single statements are answered is the order of the commits. A transaction that only read takes the place of its first statement, where its view begins. So does one whose `SET NOT NULL` or `DROP NOT NULL` met a column that was already so. Whether it was follows from the history: the table as created, the changes committed before, and the transaction's own. If another session changed the table in between, nobody knows, and the `ALTER` counts as a change. A transaction whose `COMMIT` a deferred check refused wrote nothing, and takes the place of its view too. `SET CONSTRAINTS ALL` does not begin the view, and neither does a statement that reads nothing, such as `SELECT 1 / 0`, under `READ COMMITTED`, which these sessions use, but `SET CONSTRAINTS` with a name does, because Tenax looks the constraint up.

PostgreSQL gets the same tables, and each committed transaction runs as a whole in that order, including savepoints and statements that failed. Every answer, command tag and SQLSTATE must equal Tenax's, with rows as a multiset unless ordered by the whole key, and the tables at the end must agree. Transactions that ended in `40001` or were rolled back are left out of the commits, but their statements are still checked where their first statement took their view. A `40001` is a finding unless another session committed a writing transaction after the failed transaction's first statement and before its end.

Each failed case prints one line: the seed and number that repeat it, all statements with their sessions, and both answers. It succeeds only if every case agrees and `tenax` ended cleanly. It creates the database `tenax_replay` and drops it at the end, and each case's own tables are dropped on both servers.

The command also counts the transactions that ended in `40001`, and fails if there are more than `testkit/conflicts.toml` allows: cases without constraints and cases with them are held to their own number, each scaled by the drawn cases of its kind, while a run of fewer than 1,000 drawn cases only prints the counts, and all adapted isolation tests with `--causes` are held to the same file. With `--tenax testkit/out/testkit`, `--causes` makes Tenax name the cause of every conflict, fails if a conflict has no cause or a cause has no commit behind it, prints a line that counts the causes by kind of place, and cannot be used together with `--mistake`.

`--orders` runs every order of two small transactions in place of the drawn cases: each transaction begins before its first act and commits after one or two acts over rows 1, 2 and 3 of one table, and every interleaving of their steps runs once. The cases are cut into four parts that follow each other and run at the same time, each with its own sessions and its own database on both servers: `tenax_replay`, `tenax_replay_2`, `tenax_replay_3` and `tenax_replay_4`. Their numbers and judging are those of one list of all cases. In each part the table is created once and refilled with `TRUNCATE` and one `INSERT` in its own session before each case, on both servers. A `40001` between transactions that touch no row in common fails too. The command prints how many cases ran, how many transactions committed and how many ended in `40001`, and fails if either count is zero; `--orders --case N` repeats one case, in `tenax_replay` alone.

With `--tenax testkit/out/testkit`, `--mistake` builds a [mistake](#a-server-for-tests) in on purpose, and the command succeeds only if it is found. `lost-range` shows that a missing conflict range is noticed, also in the drawn cases, including the reference key and children key of a foreign key. `lost-entry` and `lost-cascade` show that a missing index entry and a missed referential action are noticed in the drawn cases, and `rolled-back-runs` and `due-forgotten` that a deferred check is noticed which runs although it was rolled back, or does not run although it is due. `wide-range` needs `--orders`; its case 1495 shows it at once. Under a mistake, Tenax may refuse the first rows of a case; the difference then shows in the tables.

## A server for tests

`testkit serve` is the real server of `tenax serve`, with the same options and a few more. So the commands here that take `--tenax PROGRAM` also
take `--tenax testkit/out/testkit`, except `passwords`, which needs `tenax user` too. The released program has none of these options:

| Option | What it does |
|---|---|
| `--smallest-sizes` | Gives every internal size, such as rows per batch or numbers per sequence block, its smallest value |
| `--plans nested-loop` | Starts every session with `enable_hashjoin` and `enable_mergejoin` off, so that every join is a nested loop |
| `--plans plain` | Runs the plain plan of every query: joins in the written order, then `WHERE`, then the rest |
| `--causes FILE` | Empties this file and writes one line of JSON into it for each commit that failed with a conflict |
| `--retry-once` | Refuses the first commit of every statement that may be repeated, so that the server must repeat it |
| `--mistake stale-read` | After a commit of user rows, one new transaction does not see it |
| `--mistake needless-conflict` | Every third commit of user rows fails with a conflict that nothing caused |
| `--mistake lost-range` | FoundationDB never hears which rows, index entries and foreign-key keys of user tables were read |
| `--mistake lost-schema-range` | FoundationDB never hears which versions and names of the catalog a transaction used |
| `--mistake wide-range` | A read of one row conflicts with every write to its table, and a read of an index entry with every write to its index |
| `--mistake lost-write` | Now and then a commit is acknowledged without one row that it wrote to a user table |
| `--mistake lost-entry` | Now and then a commit is acknowledged without one index entry that it wrote to a user index |
| `--mistake lost-cascade` | Now and then a commit is acknowledged without what a referential action wrote to a child table |
| `--mistake done-twice` | Now and then a commit that landed is reported as a conflict, so it is done again |
| `--mistake rolled-back-runs` | `ROLLBACK TO` keeps the deferred foreign key checks of the changes it takes back, and they run |
| `--mistake due-forgotten` | A deferred check that `SET CONSTRAINTS ... IMMEDIATE` ran behind a savepoint does not run again after `ROLLBACK TO` |

`lost-cascade` sees keys and values, not statements. It takes the writes to a table as those of a referential action if the table has a foreign key to another table with `CASCADE`, `SET NULL` or `SET DEFAULT`, and every row of it that the commit writes referred, in what was committed before, to a parent key that the same commit takes away, and is now deleted or refers elsewhere. Every eighth commit with such a table loses that table's rows and index entries. A table that references itself is not struck for that key. This is right unless a transaction itself deletes or moves a child of a parent that it also removes; then its own writes can be lost, which is a mistake too.

A line of the file has the `read_version` of the failed transaction, `is_renewal` if it only wanted to renew its snapshot, and `ranges`: each range that
conflicted, with its place in words and the `commits_of_this_server` that wrote into it later. `explained` is `false` if there is no such commit.

- Only commits of this server are known, so run one server on the cluster.
- A commit whose outcome is unknown is not known either.
- Commits are kept for about ten seconds, twice as long as a transaction can live.
- A name is read as the failed transaction saw it, so a table that was dropped in the meantime still has one. A number stands where no name was found.

## Timeouts

`timeouts` checks `statement_timeout`, `transaction_timeout`, `idle_in_transaction_session_timeout` and `idle_session_timeout`.

```
blood build testkit.main -o testkit/out/testkit
blood build tenax.main -o testkit/out/tenax
testkit/out/testkit timeouts --tenax testkit/out/tenax
testkit/out/testkit timeouts --tenax testkit/out/tenax --seed 7 --cases 2000
```

A small model says what a session with these settings hears, and when it is closed. The command draws sessions from a seed and plays each one in real
time, first against PostgreSQL, which judges the model, and then against Tenax. Without `--tenax` only PostgreSQL judges the model.

A tick is 200 ms. Silences and sleeps are whole ticks, and limits are a whole number of ticks and a half. So a limit never runs out when something else
happens. A case in which two limits would run out at the same moment is cut short before that. 50 sessions run side by side.

Compared are the ends of commands, errors, `ReadyForQuery` and the end of the connection, which must come within half a tick of the model. Rows and
notices are not compared. A busy computer can disturb a case, so a case that differs is played again alone and counts only if it differs again. More
than 5 % of the cases played again is a failure too.

Two differences are not drawn:

- In PostgreSQL `statement_timeout` also ends the `Parse` and `Bind` of a `COMMIT` or `ROLLBACK` whose client is slow. In Tenax
  [the end of a transaction has no limit](../docs/server.md#time-limits-of-a-session).
- PostgreSQL sends the answers of an open pipeline early when it adds a warning. Tenax keeps them until `Flush` or `Sync`, because it cannot
  [retry](../docs/transactions.md#automatic-retry) what it has sent.

`blood test` plays such cases against Tenax's `Connection` with a clock that does not wait (`timeouts/connection_timeouts_tests.blood`).

## Real drivers

Five small programs use real drivers, as an application would: `psql`, `libpq` (C), `psycopg` (Python), `jdbc` (Java) and `tokio-postgres` (Rust).
Each does the same list of things and prints what its driver gave it. The command runs every program against PostgreSQL 18.6 and then against
`tenax`, and fails unless both outputs are the same byte for byte.

```
blood build testkit.main -o testkit/out/testkit
blood build tenax.main -o testkit/out/tenax
docker compose build drivers
testkit/out/testkit drivers --tenax testkit/out/tenax
testkit/out/testkit drivers --tenax testkit/out/tenax jdbc psycopg
```

It starts [a cluster for Tenax](#a-cluster-for-tenax).

It takes a few minutes. The programs and their drivers are in the image `tenax-drivers:3`, so nothing is installed on your computer. After a change
in `testkit/drivers/`, build the image again.

| File in `testkit/out/drivers/` | Contents |
|---|---|
| `<name>.postgresql.txt`, `<name>.tenax.txt` | What the program printed against each server |
| `<name>.diff` | The difference between them, empty if there is none |

Every program prints the same 25 sections: five about the login, then simple queries, several statements in one text, parameters, `NULL`, a statement
that the driver prepares by itself, a row limit, a pipeline, errors, an error in a transaction, commit, a table in text and binary form, savepoints,
a transaction that lost its snapshot, isolation levels, application name, time zone, cancel, query timeout and a second connection. The JDBC program
prints one more section, `metadata`, for `DatabaseMetaData`: `getTables`, `getColumns`, `getPrimaryKeys`, `getIndexInfo`, `getImportedKeys`,
`getExportedKeys`, `getCrossReference`, `getBestRowIdentifier`, `getVersionColumns`, `getMaxColumnsInIndex`, `getSQLKeywords`, `getTableTypes`,
`getCatalogs`, `getSchemas`, `getTypeInfo` and `getFunctions`. A program that
leaves one out, prints one twice or empty, ends early or writes to standard error counts as failed, also if it does so against both servers.

To run one program alone, against any server on this computer: `docker compose run --rm drivers /drivers/psql 127.0.0.1 15418`.

The programs use only what Tenax has. When a milestone adds something that drivers use, add it to the programs. Left out so far:

| Left out | Because the driver then sends | Comes in |
|---|---|---|
| JDBC: `getTablePrivileges` and `getColumnPrivileges` | Queries on `relacl`, whose type `aclitem[]` Tenax does not have | Milestone 13.1 |
| JDBC: the remarks of built-in functions in `getFunctions` | A query on `pg_description`, which has no rows for PostgreSQL's own objects | No milestone yet |
| tokio-postgres: a type that is not built into the driver | A query on `pg_type` | Milestone 11, with the types that need it |

## Recorded applications

`replay-app` replays protocol messages and SQL from a real application, such as Gitea 28.5.0, Keycloak 26.8.2 or
Temporal 1.33.0, against Tenax and PostgreSQL 18.6. `testkit/apps/record.py` records an application on Linux with
Docker host networking: it runs the pinned image and the local `tenax-oracle:18.6` image built in [Set up](#set-up), with
`testkit capture-app` between them. The Gitea workload uses the API, restarts Gitea and checks its data. The Keycloak
workload keeps the default schema migration setting, so its first start updates its schema, uses the admin and OIDC
APIs, restarts Keycloak and checks its data. The Temporal workload runs its schema tool, registers namespace `record`,
exercises five workflows and reads the first workflow's history, and restarts the server once. Only recording uses the
application images or the Temporal Python SDK; replay needs neither. The recording keeps whole transactions in
completion order; `# overlaps=N` counts overlapping pairs, and a replay makes no claim about concurrency or waiting.
After building `testkit` and `tenax` as in [Set up](#set-up) and
[the regression tests against Tenax](#the-regression-tests-against-tenax):

```
python3 -B testkit/apps/record.py gitea --out testkit/out/gitea.wire.gz
python3 -B testkit/apps/record.py keycloak --out testkit/out/keycloak.wire.gz
testkit/out/testkit replay-app gitea
testkit/out/testkit replay-app keycloak
testkit/out/testkit replay-app temporal
```

Temporal recording needs the Python SDK in a virtual environment of its own:

```
python3 -m venv testkit/out/temporal-venv
testkit/out/temporal-venv/bin/python -m pip install --require-hashes --only-binary :all: --requirement testkit/apps/temporal-requirements.txt
```

Start `record.py temporal` with that environment's Python:

```
testkit/out/temporal-venv/bin/python -B testkit/apps/record.py temporal --out testkit/out/temporal.wire.gz
```

Redmine 7.0.4 and Nextcloud 35.0.4 are recorded with `record.py redmine` and `record.py nextcloud` and replayed with
`--recording FILE`. A recording never leaves the computer that made it, because of their licences (see
[Recordings count as code](../docs/choices.md#recordings-count-as-code)). `python3 -B testkit/apps/rate.py measure redmine`
(or `nextcloud`) pulls the image, records into a temporary directory below `testkit/out`, replays the recording, and shows
only numbers: it prints each step and how it ended, and writes only the checked counts to
`testkit/out/app-APP/rate.json`. The recording is removed at the end. CI runs it on pushes to `main` and by hand, but not
for pull requests. `python3 -B testkit/apps/rate.py table DIR` prints one table of all five applications from the
`rate.json` files below `DIR`.

On Tenax, the replays of Keycloak and Nextcloud send `-c tenax.skip_locked=for_update` as the startup option
([ADR-0046](../docs/decisions/0046-skip-locked-opt-in.md)).

`capture-app` finds non-boolean bound parameters in `INSERT`s: values for columns named `secret`, `secret_data`,
`registration_token`, `privatekey` or `private_key`, and for config rows whose `name` is `secret` or `privatekey`. A
whole bound parameter or reply value that equals one of them becomes `x` of the same length; it cannot discover a
secret that occurs only in a literal or `UPDATE`. It replaces email addresses outside `localhost`, `example.com`,
`example.org` or `example.net`, the subdomains of those three example domains, or domains ending in `.example`, `.test`
or `.invalid`, with digits of the same width. `bytea` parameters in hexadecimal are looked into as well, but SQL
literals inside a `Query` text are not. A recording with an unmasked address is refused, and the `# masked=` and
`# addresses=` headers count the masked values and replaced addresses. A recording that contains the host name or the
home directory of this computer is refused. Inspect the unpacked recording for other secrets before you commit it.

`testkit/apps/recordings/gitea.wire.gz`, `testkit/apps/recordings/keycloak.wire.gz` and
`testkit/apps/recordings/temporal.wire.gz` are the checked-in recordings; `--recording FILE` replays another, such as one just recorded. `--first N` and `--last M` score executions N to M (both
inclusive, from 1), while the prerequisite prefix through M runs. A passed list begins with
`# recording=<sha256 of the uncompressed wire text> distinct=<passed>/<all>`, followed by one line for each passed
execution identity. `--check` requires complete Git history and cannot go with `--first` or `--last`; it rejects a
working list whose recording digest is stale or whose list is malformed, empty or missing a header. Every older headed
list must keep at least its distinct share, and an earlier list with the same recording digest must also keep all of
its execution identities. Lists without a header are protected through the first headed list and later versions with
its recording. CI runs `--check` and compares the new `passed.txt` byte for byte with that file, so a newly passing
execution or changed header fails until it is recorded.

Each execution is one SQL statement with its own replies, setup exchanges and non-null parameter bytes; each `Execute`
in a batch and each repeat with a row limit is an execution of its own. The command starts its own
PostgreSQL and [Tenax cluster](#a-cluster-for-tenax), replays the script twice on fresh PostgreSQL databases, and fails
unless both agree at every exchange before it runs Tenax. Two servers number the application's own objects differently,
so these numbers get names in the order in which they appear in the types of messages and in the rows of columns of type
`oid`. Each number has one name and each name one number. A recording also writes the name only where a later statement reads
nothing but tables of `pg_catalog`, has no `WITH` and no subquery or function in `FROM`, and compares one of their `oid` columns with the number by `=`, `<>` or
`IN`; everywhere else the number stays as the application sent it, so a statement that looks for an object in another way, for
example with `'16387'::regclass`, in a `WITH` or beside a table of the application, can fail for that reason alone. A failed statement can therefore make a later one fail too,
but a number that already stands for another object never passes. If the replayed server has not sent the object yet, the
statement counts as failed. Only these names and the order of consecutive `DataRow`s are ignored. The order is ignored
for a statement without row order: a `SELECT` without `ORDER BY` or `INTO`, or an `INSERT`, `UPDATE`, `DELETE` or
`MERGE` with `RETURNING` (an `INSERT` only if its query has no `ORDER BY`). Rows that differ only in the order among
equal `ORDER BY` keys pass if every key is a plain column of the result. Both sides must have the same rows: if a `LIMIT`
cuts between equal keys and the servers return different ones, the execution counts as failed, because nothing in the
recording can tell that from a wrong value.
Physical size figures for indexes in `pg_class` can differ, because Tenax has no PostgreSQL index pages; such an
execution still fails. A capture difference from the fresh replay is classified as serial order, not proven caused by
it. Those executions and their consumers (through setup or a returned parameter value) are unscored; the run fails
above 1% of distinct SQL. If a new recording is refused for that reason, because overlapping transactions saw each
other in another order than they finished, record again. An execution passes when all replies match; a distinct SQL
passes only if all its scored occurrences pass. It writes `scoreboard.md`, `details.txt`, `passed.txt` and `rate.json` under
`--out` (default `testkit/out/replay-app`). `rate.json` holds `app`, `executed`, `executed_passed`, `distinct`,
`distinct_passed`, `failures` by SQLSTATE or kind (`not sent`, `other rows`, `other answer`), and `problems`. A replay
fails when `problems` holds any of `the replay broke off`, `Tenax did not stop cleanly`, `XX000`, `damaged data` or
`incomplete data check`.

## Load test

The load test shows how `tenax` behaves with far too many clients, and with clients that misbehave.

```
blood build testkit.main -o testkit/out/testkit
blood build tenax.main -o testkit/out/tenax
testkit/out/testkit load --tenax testkit/out/tenax
testkit/out/testkit load --tenax testkit/out/tenax --small
testkit/out/testkit load --tenax testkit/out/tenax --only slow
```

Each scenario starts its own server with fitting settings, prints what it measured next to the bounds, and stops the server. The command
fails if a value is out of its bound. All scenarios of a run share [one cluster](#a-cluster-for-tenax).

| Scenario | What happens | What must hold |
|---|---|---|
| `idle` | 5,000 clients log in and then do nothing. 50 new clients come one after the other | New clients are served quickly, a connection costs little memory, no new threads, and all 5,000 still answer |
| `logins` | 20 clients run `SELECT 1` in a loop. Then 5,000 logins start and never finish | The 20 clients keep most of their rate and lose no connection, and a cancel request still works |
| `overload` | 400 clients send more statements than the server may run or queue, while 20 others use transactions | Statements that are too many get error 53000 quickly, the rest keep their rate, `COMMIT` is never refused, and the rate comes back afterwards |
| `slow` | 1,000 clients ask for large results and never read them | The server closes them after `tenax.client_write_timeout`, others are still served, and memory stays bounded |
| `nested` | Statements as large as a message may be (64 MiB), nested in six ways, and one text of many small statements | Each gets an answer or an error, and the same client is served afterwards |
| `large` | One client sends messages of 64 MiB, one after the other and of five kinds. Another runs `SELECT 1` in a loop | Every message is answered, and no `SELECT 1` waits long. The table names the kind with the longest wait |
| `greedy` | With a budget of 256 MB for statements, clients send texts that cost too much to parse, and then prepare one large statement after the other | What does not fit gets error 53200, memory stays near the budget, another client that runs `SELECT 1` gets no error and 99 in 100 of its answers come within a bound, and what the clients held is free again once they are gone |

`slow` measures the rate of the other clients three times: while the large answers are made, while nobody reads them, and while the server closes
those clients. The first rate is much lower, because the others then share the queue with 1,000 large statements.

With `--small` there are about a twentieth of the clients, the times are short and the bounds are loose. The messages of `large` stay as large, but there
are fewer. It is for slow shared machines, and CI runs it.
The large test belongs [before each milestone gate](../docs/workflow.md#ci). The numbers of clients, the times and the bounds are in `load_plan.blood`,
one set for each size.

The test needs Linux, because it reads the server's memory and threads from `/proc`. It raises its own limit of open files, and the server
inherits it. If the hard limit is too low, it says so; raise it with `ulimit -n`. The large test needs about 8 GB of free memory. It stops a scenario
if the server holds more than the limit in `load_plan.blood`, and it stops as a whole if it takes longer than its time limit.

## Large runs without faults

`large` loads several gigabytes through SQL into one `tenax` server on a real FoundationDB, goes just below and just above every size limit, makes
FoundationDB split a range on the way, and reads everything back unchanged. It injects no faults.

```
blood build testkit.main -o testkit/out/testkit
blood build tenax.main -o testkit/out/tenax
testkit/out/testkit large --tenax testkit/out/tenax
testkit/out/testkit large --tenax testkit/out/tenax --small
testkit/out/testkit large --tenax testkit/out/tenax --gigabytes 5 --engine ssd
```

It needs [Set up](#set-up) steps 1 to 4 (the parser library, FoundationDB's client and server, and the Blood packages), and no PostgreSQL. It starts one `fdbserver` with the
`ssd-rocksdb-v1` storage engine by default (`--engine` takes another, such as `ssd`) and one `tenax` server, and stops both at the end, also after a
failure, removing their files below `testkit/out`. Only FoundationDB's logs of the last run stay, in `testkit/out/large-fdb-logs`. The deep tests
upload them if this test fails.

Before it starts it checks that `testkit/out` has four times the free disk the load needs: 12 GB for the default 3 GB, and 1.2 GB with `--small`
(300 MB). The load size follows `--gigabytes`, and the seed of the generated rows follows `--seed`.

The parts, each with its own lines in the result table:

- **Load:** 4 connections load `big (id bigint PRIMARY KEY, bucket int NOT NULL, payload text NOT NULL)`, with an index on `bucket`, using
  `COPY big FROM STDIN WITH (CHUNKED true)`. Each connection takes a quarter of the ids. Payloads vary from 0 to 4,000 bytes, except every
  hundredth row, which has 200,000 bytes and is stored in pieces. The seed and id produce each payload by a plain function, so any row can be
  checked without keeping the table in memory.
- **Splits:** the locality report of `tenax` shows the shards of `big` before the load and is asked again every second for at most two minutes
  until the table has more than one shard and more than before. With `--small` the shards are shown, but a split is not demanded.
- **Keys:** the largest text primary key that fits is accepted, one byte more is refused with `54000`, and the row comes back by its key. The
  same is tried for an ordinary index on a text column, whose entries also hold the primary key.
- **Pieces:** rows with payloads from 89,900 to 90,100 bytes and from 179,900 to 180,100 bytes, one byte at a time, are written and read back
  unchanged. They cross the borders of one, two and three stored pieces whatever the small row overhead is.
- **Transactions:** the largest transaction that fits is found by halving the length of its last row, after 100 rows of 80,000 bytes. Every
  attempt of the search is rolled back; only the largest is committed on FoundationDB and its rows are checked. One more byte fails with `54000`
  and leaves nothing behind. The accepted payload sum must lie between 8,500,000 and 9,000,000 bytes.
- **Results:** a row built by `SELECT repeat('x', N)` 1,000 bytes below `tenax.result_buffer` comes back with the right length, one 1,000 bytes
  above fails with `53200`, and the connection still answers afterwards.
- **More than five seconds:** one transaction counts and sums all of `big` until it is older than 12 seconds, with the same answer each time,
  then inserts into another table and commits. The run shows how long it took and fails if it was shorter than 12 seconds.
- **Read back:** `COPY big TO STDOUT` streams every row through one connection and checks each against its id, with no id missing or doubled.
  A count with a condition on `bucket` must find them all too. It is answered from the index alone, so it fails if an entry is missing. This
  statement outlives its snapshot too.

The load and the read back take most of the time on a full run. Waiting for a range to split can add up to two minutes, and the long transaction
always takes at least 12 seconds. The limit checks themselves are quick. The `--small` run keeps every limit test but loads and reads far less,
for a quick check on a shared machine.

## Two servers on one cluster

A cancel request may arrive at another server than the one of its session. That server
[passes it on](../docs/server.md#cancel-requests) through FoundationDB. `cluster` checks this, and what both servers read and write, with two real `tenax` programs, A and B.

```
blood build testkit.main -o testkit/out/testkit
blood build tenax.main -o testkit/out/tenax
testkit/out/testkit cluster --tenax testkit/out/tenax
```

It starts [a cluster for Tenax](#a-cluster-for-tenax). A cluster given with `--cluster-file` may have other servers at the same time. The command prints what it measured next
to the bounds, and fails if a value is out of its bound.

| What happens | What must hold |
|---|---|
| Clients log in to both servers | Each server has one number, and the two differ |
| Sleeping statements are cancelled through the other server, one at a time and several at once | Each ends with `57014` within 2 seconds |
| A request with a wrong secret, and one for an idle session, go through the other server | No statement is cancelled by them |
| A creates, fills and changes a table. B reads it and changes a row | Each reads what the other wrote |
| Transactions on A stay idle for 30 seconds, and after 10 of them B changes rows | A transaction commits if nothing it read changed, or if it only read. Otherwise it gets `40001`, and nothing of it stays |
| B is killed, and a request for one of its sessions goes to A | A goes on serving its clients and cancelling their statements |
| A stops | The record of A is gone, and that of B is still there |
| A server is started again | It reads the same rows, every column, and the tables are dropped |

Each cancel request is sent once. A killed server does not give up its number, so its record stays until another server
[removes it](../docs/server.md#the-server-number). The command does not wait for that.

## Advisory locks between three servers

An [advisory lock](../docs/transactions.md#advisory-locks) holds for all servers of a cluster. The simulations cannot show
what happens with real processes, sockets, watches and clocks, so `locks` checks it with three real `tenax` programs, A, B
and C. They run with `tenax.max_running_statements=4`.

```
blood build testkit.main -o testkit/out/testkit
blood build tenax.main -o testkit/out/tenax
testkit/out/testkit locks --tenax testkit/out/tenax
```

It starts [a cluster for Tenax](#a-cluster-for-tenax). Besides SQL it reads only the records of the servers and the keys
of locks and waits in FoundationDB, so a cluster given with `--cluster-file` must have no other user of advisory locks.
The command prints what it measured next to the bounds, and fails if a value is out of its bound or if the run takes longer
than its time limit. Then it says what it was waiting for.

| What happens | What must hold |
|---|---|
| B and then C ask for a lock that A holds, and it is unlocked twice | It goes to B and then to C, each soon enough to show that the server's watch works |
| Many more sessions of B than it has places wait for one lock | Another session of B is answered at once, and all waiters get the shared lock together |
| A wait has a `lock_timeout`, gets a cancel request through another server, or its client closes the socket | `55P03`, `57014`, and nothing stays in the line |
| A session of A and one of B wait for each other | Exactly one fails with `40P01`, and after its `ROLLBACK` the other has its lock |
| B is killed while it holds a lock that A waits for | A gets it, and only once the record of B is gone |
| C is stopped with `SIGSTOP` while a transaction of one session holds a lock and has written a counter, and another session holds a second lock without an open transaction | A gets both locks once the record of C is gone and writes the counter. After `SIGCONT`, the `COMMIT` of the first session and a plain `INSERT` of the other into a second table fail with `57P01` or find their connection closed, the counter has grown once, the second table is empty, and a session of C without a lock goes on |
| All sessions are closed | No key of a lock or a wait is left |

B is killed and C is stopped at the same time, so the run waits only once for their records to be removed.

## One address for clients

Clients reach all servers at [one address](../docs/architecture.md#how-clients-reach-a-server), through HAProxy. `one-address` starts the containers of
`compose.servers.yaml` (FoundationDB, three servers, HAProxy and PgBouncer), sends clients to that address, and disturbs the servers meanwhile.

```
blood build testkit.main -o testkit/out/testkit
blood build tenax.main -o testkit/out/tenax
testkit/out/testkit one-address
testkit/out/testkit one-address --only restart --seed 7
```

It needs Docker, and FoundationDB's client library ([pkg/fdb-ffi/README.md](../pkg/fdb-ffi/README.md)). The containers belong to a project
`tenax-one-address-<process number>` with free ports, and are removed at the end. If a run was killed, the next one removes what it left.

In every scenario, short visits come all the time. A visit logs in, sends a few statements, checks the value of each answer and leaves. The command prints what it
measured next to the bounds, and fails if a value is out of its bound. If something failed, it also prints the last lines of the servers' and
HAProxy's logs, without the servers' lines about single statements.

| Scenario | What happens | What must hold |
|---|---|---|
| `cancel` | Sleeping statements on all servers are cancelled through HAProxy, first one after another and then all at once | Each ends with `57014` within 2 seconds, and no other statement is hit. Some requests reach the server of their session, and some another one |
| `kill` | One server is killed | Its sessions end at once. Nobody else loses a session or a statement, and new clients are served. Only a client that is just connecting to the lost server when HAProxy gives it up is cut too, and must connect again |
| `restart` | Each server in turn is stopped and started again | No visit fails. A statement that can end before the shutdown timeout is answered, and a longer one gets `57P01` when the timeout is over, not before |
| `pause` | Each server in turn stands still for 1 to 3 seconds | Everybody waits, and nobody loses anything |
| `vanish` | One server is cut off from the network | Its clients are cut off within 12 seconds and served when they connect again. HAProxy gave it up because its health check got no answer. As in `kill`, a client that is just connecting to it at that moment is cut too |
| `add` | A fourth server joins, and is taken away at the end | No client reaches it before it is ready. It fills slowly, and then holds its fair share of the open sessions and goes on getting new ones. HAProxy is not restarted |
| `pool` | The clients use PgBouncer. Statements are cancelled, then one server is stopped and started again | PgBouncer needs fewer connections than it has clients. At most 1 in 100 statements is lost during the stop, and only together with its server connection |

`--seed` changes the choices: what the visits do, how long statements sleep, and which server is hit.

## Well-known workloads on four servers

These workloads run on four Tenax nodes with three copies of the data, each with one command.

| Option | What runs | What is checked |
|---|---|---|
| `--only tpcb` | `pgbench`'s built-in TPC-B-like workload on four Tenax nodes | Every confirmed transaction has one row in the history, the tables hold the expected numbers of rows, and every account, teller and branch holds the sum of its history |
| `--only scan` | One transaction in five reads a fifth of a table and writes one result, while the others change two rows of it, on four Tenax nodes and on PostgreSQL, both at `SERIALIZABLE` | One result for each confirmed scan; every scan saw one whole fifth in one state; no row is missing; every confirmed update changed its two rows once; every fifth still sums to 0. The page shows the share of scans that commit |
| `--only sysbench` | sysbench's eight OLTP workloads on two `sbtest` tables on four Tenax nodes, or on the database named with `--database` | Every table holds the loaded rows and ids before `oltp_insert`; the sum of `k` grows by one for each update-index transaction and stays unchanged for point select, read-only and update-non-index; insert grows the rows by its transactions; delete removes exactly the rows its `write` counter counts; each check notices a planted mistake |
| `--only tpcc` | BenchBase's TPC-C derived workload, unaudited, without keying and thinking times, with its own tables and ten foreign keys on four Tenax nodes, or on the database named with `--database` | The twelve consistency conditions of TPC-C after loading and after every round; the loaded row counts and the confirmed NewOrder and Payment rows; each check notices a planted mistake, planted once after the last round |

The short form shows that everything works:

```sh
testkit/out/testkit bench-cluster --tenax testkit/out/tenax --small --only tpcb
testkit/out/testkit bench-cluster --tenax testkit/out/tenax --small --only scan
testkit/out/testkit bench-cluster --tenax testkit/out/tenax --small --only sysbench
testkit/out/testkit bench-cluster --tenax testkit/out/tenax --small --only tpcc
```

Without `--small` the command needs 32 processors and a quiet machine. The page also shows where the time of a statement went. Add `--draft` to print the page without saving it; otherwise the run saves its page.

Each workload starts its databases, creates and loads its tables, and runs its rounds. It checks the data after loading and after every round. Every check also shows that it can fail: the command plants the mistake that the check looks for inside a transaction, expects the check to find it, and rolls it back. A run fails if a check misses its mistake, if a statement fails, or if wrong rows stay behind.

The exit status is 0 when every check passes, 1 when a check fails and nothing is saved, and 2 when the command cannot run, including a usage error.

## Faults on a real cluster

`faults` starts the containers of `compose.faults.yaml`: a FoundationDB of 14 processes that keeps two copies of everything, three servers behind
HAProxy, three writers and a container of SQL clients. It then disturbs them while all of these work, and judges the records afterwards.
The database gets two commit proxies, so that one of the three stateless processes is [to spare](../docs/foundationdb.md#limits).

```
blood build testkit.main -o testkit/out/testkit
blood build tenax.main -o testkit/out/tenax
testkit/out/testkit faults
testkit/out/testkit faults --seed 7 --only 3
testkit/out/testkit faults --rounds 5
testkit/out/testkit faults --clusters 2
testkit/out/testkit faults --part flood
```

It needs the same as [`one-address`](#one-address-for-clients), and Linux. The project is called `tenax-faults-<process number>`, and those of a second and a third
cluster `tenax-faults2-…` and `tenax-faults3-…`. Its containers are removed at the
end, and the next run removes what a killed one left. It opens many files, so raise the limit first if it is lower (`ulimit -n 4096`).
Do not run more than two clusters at a time, counting those of every run: every container keeps an ARP entry for each other one, and the kernel limits those of the
whole computer (`net.ipv4.neigh.default.gc_thresh3`). `--clusters 3` may need that limit raised.

A round has 24 faults in 6 schedules, in an order that `--seed` draws. Each schedule has data of its own and is judged alone. `--only` runs one schedule of the
round, and `--rounds` makes the run longer. The [flood](#the-flood) comes last. `--part schedules` and `--part flood` run only one of the two.

`--clusters` plays the schedules on up to 3 clusters at the same time, and each cluster takes the next schedule that nobody has taken. What a schedule draws does not
depend on the cluster that plays it. The flood runs alone, on the first cluster, after the schedules of all of them. The other clusters are taken down before it,
unless something has failed already or a mistake is built in. If a schedule does not run to its end, its cluster plays nothing more, the others finish the schedule they are in, and the run
fails. The clusters share the machine, so a schedule can take longer beside another one, and the judges that measure time have less room.

| Fault | What it does | Who is hit |
|---|---|---|
| `kill` | `SIGKILL`, and a new start some seconds later | A FoundationDB process of each role, also the elected ones, a server of Tenax and a writer |
| `freeze` | The process stands still and then goes on | A log server, a storage server, a server of Tenax, and an elected process or a coordinator |
| `stutter` | Many short freezes, one after another. It is not a slow network | A storage server or a commit proxy |
| `silence` | Packets vanish in both directions, without an answer | One process, or one of each kind at once: a minority with one of the three coordinators |
| `mute` | What the node sends vanishes. It still hears the others | A log server and a writer |
| `deafen` | What is sent to the node vanishes. The others still hear it | A server and a writer |
| `refuse` | Sending fails at once with an error, in both directions | A storage server or the cluster controller |

The writers use `tenax-txn` directly, and the SQL clients write through HAProxy. Both do the errands of `history/errand.blood`, as the
[simulation of whole servers](../docs/testing.md#the-simulation-of-whole-servers) does: they move money between accounts, append to lists and claim slots that
only one can have. Now and then an SQL client leaves right after it sent `COMMIT`, so it never learns how its transaction ended. Meanwhile one SQL client adds and drops a column, a unique index and a table. More SQL clients, the visitors, only ask for values.

Beside them, the SQL clients also run a market workload derived from TPC-C with five kinds of transaction: order, payment, delivery, order status and stock level. One client checks the consistency of orders, payments and stock from one read-only transaction, during the faults and after recovery. Two connections to different servers run a family of foreign-key and DDL operations: child before parent, a deferred check, `ON DELETE CASCADE`, and adding and dropping a constraint and an index.

| What is checked | What must hold |
|---|---|
| Each fault | It took effect, in the chosen direction only, and was over afterwards. A fault without effect fails the run |
| The writers' record | The [history checker](../docs/testing.md#the-history-checker) finds nothing, with the place of each commit in FoundationDB's order |
| The SQL clients' record | Its transactions have [one strict order](../docs/testing.md#records-without-versionstamps), worked out from the values that they read |
| The money | The sum never changes, neither at the end nor in any audit |
| The lists | Every acknowledged append is there, once, and nothing is there that nobody sent |
| The slots | Each has one owner, who was told so or may have landed. Whoever was refused was refused by an owner |
| The schema | Every object is there or not as the changes say, and each index names exactly what the rows hold |
| A minority | Its writer commits nothing while it is cut off, and the others go on |
| The visitors | Nobody gets a wrong answer, and nobody is troubled while there is no fault |
| FoundationDB | Its own `consistencycheck` comes to its end after each schedule and finds nothing |
| Tenax's data check | After each schedule and after the flood, beside FoundationDB's check, it finds no damage and comes to its end; an incomplete check fails too |
| The market | Orders, payments and stock agree in every market snapshot, during the faults and after recovery |
| The market's receipts | Every order and payment matches its client's attempt and values: one after an acknowledged commit, at most one after an unknown end, and none after a refusal or a rollback |
| Sequence and identity | No `nextval` or identity number is returned twice, also after a rollback |
| The family | Child before parent commits, the broken row fails with `23503` at `COMMIT`, a cascade delete leaves no child, the constraint and index come and go, and DDL on one server never lets an open writer of the other commit stale |

At the end, a table shows how long nobody could commit after each kill. It fails if the usual pause is longer than the time for which a transaction is repeated,
if any pause is longer than the default of `tenax.queue_timeout`, or if too few commits of the whole run were left in doubt.

A run that fails keeps the logs of every FoundationDB process in `testkit/out/faults-fdb-logs`. The deep tests upload them. They say what the cluster did
during a long pause. With several clusters these are the logs of the ones that failed, or of all of them if only a judge over the whole run did, and those of the
second and third cluster are in `cluster-2` and `cluster-3` below that folder.

### The flood

Many more clients than the servers can serve at once write and sleep, and then every process of FoundationDB stands still for some seconds. Nobody helps
afterwards.

| What is checked | What must hold |
|---|---|
| The load | Statements wait before the freeze, and none finishes during it |
| The rate | It soon returns to most of what it was, and is still there at the end |
| Cancelled commits | Commits are sent while nothing answers, and then cancelled. None is told `57014`, which would mean that nothing happened. Sleeping statements cancelled at the same moment are told so, which shows that the requests arrive |
| The rows | Every acknowledged row is there once, and no refused one |

### Mistakes on purpose

`--mistake` builds in a mistake, and the run succeeds only if at least one mandatory judge finds it. For a server mistake, other SQL findings are allowed unless they show too little work or a failure the mistake cannot cause. The other writers and the fault checks must still pass.

| Mistake | What it does |
|---|---|
| `lost`, `twice` | A writer drops one acknowledged write, or applies one transaction a second time |
| `server-lost`, `server-twice` | The three servers run [`testkit serve`](#a-server-for-tests) with `lost-write` or `done-twice` |
| `idle` | Every fault is left out, also the freeze of the flood |

An incomplete data check, a failed FoundationDB check and stopping early always fail. Only `server-lost` can account for physical missing parents and extra index entries, since it omits one row write, not the whole transaction.

## Moving data between storage servers

`moving` starts the replicated cluster of `compose.faults.yaml` (14 FoundationDB processes with `double` copies on `ssd-rocksdb-v1`, three Tenax servers behind HAProxy), loads plain SQL tables, adds two more storage servers (`storage-6`, `storage-7`) and later excludes and stops two existing ones (`storage-1`, `storage-2`) while 8 SQL clients write continuously through HAProxy.

```
blood build testkit.main -o testkit/out/testkit
blood build tenax.main -o testkit/out/tenax
testkit/out/testkit moving
testkit/out/testkit moving --small --seed 7
```

It needs the same as [`one-address`](#one-address-for-clients) and Linux. The project is called `tenax-moving-<process number>`. Its containers are removed at the end, and the next run removes what a killed one left.

A run creates `orders` (with its index `orders_customer`) and `confirmed` using plain SQL without any sharding choice. It loads 300 MB into `orders` (150 MB with `--small`), and the index holds as much again, because it covers the long column too. More does not fit: the cluster keeps its files in 8 GB of memory, and FoundationDB stops all transactions when that is nearly full. The run then waits until FoundationDB finishes moving data, and then starts 8 writers. Each writer alternates between a single `INSERT` into `confirmed`, a `BEGIN` / two `INSERT`s / `COMMIT` transaction, and an `UPDATE` on a shared `orders` row that causes real `40001` conflicts, repeating after `40001`. While they write, the command adds `storage-6` and `storage-7`, runs FoundationDB's consistency check, excludes and stops `storage-1` and `storage-2`, and runs the consistency check again. If FoundationDB's check repeats shards and cannot finish beside the writers, the writers pause for the check, start again afterwards, and the report notes it.

| What is checked | What must hold |
|---|---|
| Spread | `tenax locality` shows at least 3 storage servers for `orders` and for `orders_customer` |
| Scale-out | `storage-6` and `storage-7` take the `storage` role, hold stored bytes in `tenax locality`, and data stops moving (`in_flight_bytes` and `in_queue_bytes` are 0 in 3 looks one second apart, with `cluster.data.state.healthy` true) |
| Scale-in | `storage-1` and `storage-2` drop the `storage` role, are stopped, and the cluster stays available with `double` copies complete again |
| Consistency | FoundationDB's `consistencycheck` runs to its end after scale-out and after scale-in and finds nothing |
| Writers | Every SQLSTATE seen by writers is `40001`, no connection breaks, and every writer confirms writes in each of steps 4 to 6. The longest time without any confirmed write is shown as a note |
| Data at the end | Every confirmed row of `confirmed` is read back once with its payload, no refused row is present, every row of `orders` matches its row number (and the shared row matches the confirmed updates), and a count with a condition on the indexed column, which is answered from the index alone, finds them all |

When all of this holds, the run deletes one confirmed row itself and reads `confirmed` back again. It fails unless that second reading finds this row missing, and nothing else.

`--mistake still` builds in a mistake, and the run must fail: it neither adds nor excludes storage servers.

## The simulated store against FoundationDB

Most tests of Tenax run on a store in memory. This command runs the same scripts on that store and on a real FoundationDB 8.0.1, and fails if
the two ever differ. Both follow [the same rules](../docs/foundationdb.md#the-capability-kvstore).

```
blood build testkit.main -o testkit/out/testkit
testkit/out/testkit store
testkit/out/testkit store --small
testkit/out/testkit store --only orders
testkit/out/testkit store --seed 7 --runs 20000 --only random
testkit/out/testkit store --replay bt1_...
```

It needs a running cluster (`--cluster`) and FoundationDB's client library (`--library`), which
[pkg/fdb-ffi/README.md](../pkg/fdb-ffi/README.md) says how to download. It opens up to 1,300 files, so raise the limit first if it is lower (`ulimit -n 4096`). Use a cluster for tests only: every key from `\xfetenax/` on may be deleted. The
command deletes what it wrote, except the cluster's metadata version. Do not start two runs at the same time.

| Part | What happens | What must hold |
|---|---|---|
| `random` | Random scripts of up to four overlapping transactions | Both stores give the same transcript |
| `table` | Each operation in each state of a transaction, also when it breaks two rules at once | The same |
| `sizes` | Transactions one byte below, at and above the largest one that commits | The same |
| `orders` | Two transactions of up to two operations each, in every order | The same, and the judge agrees |
| `concurrent` | Several tasks that use the same three keys at the same time, only on FoundationDB | The judge agrees |
| `client` | What only the real client can get wrong | No problem is found |

A **transcript** holds every answer, error code, portion and conflicting range, and all data after each commit. The **judge** knows neither
store. It replays the commits in their order on a plain map and checks [the order and every conflict](../docs/decisions/0060-judge-tenax-by-commit-order.md).

The command also fails if something that must happen never did, such as a conflict or two commits with the same version. `--small` runs a
part of each. A random script that differs is made smaller for up to a minute and gets a token for `--replay`.

`blood test` needs no cluster. It judges all orders, and some random scripts, on the simulated store alone.

What is not compared, or never tried, is one list in `store_compare.blood`, which the command prints:

- Versions and stamps differ. A version is shown as the number of commits it includes, a stamp as the place of its commit. A
  conflicting range beside a stamped key can end at the lowest stamp its transaction could get, which is shown as the stamp after the last commit.
- Only snapshot reads are stopped, because a stopped read goes on, and an ordinary one then adds to the size of its
  transaction at a moment that depends on time.
- A read with a byte limit runs alone in its transaction. With others beside it, where its portion ends depends on time.
- The size of a transaction is asked for when none of its reads is open, because a read counts only once it has ended.
- `Add` never changes the bytes of a stamp, because it would calculate with the clock of the store.
- `SetVersionstampedKey` never gets a key that is only a stamp, because it would write outside the script's own keys.
- `take_answer` is asked again until all answers came.
- A random script waits for at most 2.5 seconds in all, or for at least eight. In between it depends on the other commits of the cluster
  [whether a version is too old](../docs/foundationdb.md#the-capability-kvstore).

Watches, cancelled scopes, batch priority and commits with an unknown outcome are not part of the scripts. The part `client` tries the first two on
FoundationDB, and the tests of `tenax-storage` on the simulated store.

## Orders of two transactions

`txn` runs two real transactions of `tenax-txn` in every order, on FoundationDB and on the simulated store, and judges each run. Each transaction does up to two acts on the two keys `a` and `b` and then commits: it reads or writes a key, locks a key, reads the range of both keys, or deletes that range. Some runs also renew the snapshot of one transaction between two steps.

```
blood build testkit.main -o testkit/out/testkit
testkit/out/testkit txn
testkit/out/testkit txn --small
```

It needs a running cluster (`--cluster`) and FoundationDB's client library (`--library`), as `store` does. It removes its keys and the markers it wrote when it ends. Do not start it while another `txn` or `store` runs on the cluster: `store` reads and deletes ranges that hold the keys of both. The command fails if a run breaks one of the judge's rules, or if a situation that must happen never did.

The judge demands:

1. The data at the end is what the committed transactions make of the starting data in commit order. A transaction that wrote, locked or cleared something commits with a version, and one that only read commits without one.
2. What a writing transaction read fits the state before its commit, with its own earlier writes.
3. A transaction that did not commit a change fits all its reads into one state that existed, with its own earlier writes; if the other transaction committed before its first act, it must see that commit.
4. Every `40001` has a cause: the transaction had an act, and the other transaction committed after its first act and wrote, locked or cleared a key that this transaction read or locked.
5. Each transaction ends once, only with a commit or `40001`. An unknown commit, another error or an odd event is a failure.
6. A lock holds: if both commit and one holds a lock on a key when the other commits, the other did not write, lock or clear that key.

`--small` runs a part of the scripts. A failure prints the events and the order of the steps. `blood test` runs every order of programs of up to two acts on the simulated store alone.

## New seeds

`blood test` runs every property test with the seed in its file. This command runs them with [other seeds](../docs/testing.md#new-seeds-in-every-run), and needs no server:

```
testkit/out/testkit reseed --seed 7
testkit/out/testkit reseed --seed 7 pkg/txn/simulation/simulation_tests.blood
testkit/out/testkit reseed --seed 7 --share 5
testkit/out/testkit reseed --seed 7 -- --skip-tag many_seeds pkg/txn
```

- Of the named folders and files, `blood test` gets only the [test files that can draw something new](../docs/testing.md#new-seeds-in-every-run). Without a path, it gets all such files. Options go to it as they are. A word that names no file or folder also goes to it, and without any path it then runs what `blood test` would run. If no file is left, the command says so and succeeds.
- The same number and the same files give the same seeds, so a failure of the deep tests is repeated with the number from its log, on the same commit.
- `--share 5` runs a fifth of the trials. Tests that compare a count with a fixed number then fail too, which means nothing.
- The command writes the seeds into the test files and puts the files back at the end, also after Ctrl-C. Do not edit test files while it runs. If it was killed, the next run refuses to start and names the files that still hold such seeds, and so does `blood test`.

## Proofs

Some protocols between transactions are proven: `pkg/verify` visits every state that a small model can reach, and checks the rules in each of them.
The models call the functions of `tenax-txn` that decide, so a mistake there breaks the proof.

```
blood build testkit.main --release -o testkit/out/testkit
testkit/out/testkit prove
testkit/out/testkit prove --mistakes
```

| Model | What it proves | Real code it drives |
|---|---|---|
| `model_renewal*.blood` | [Renewing the snapshot](../docs/transactions.md#renewing-the-snapshot), with lost answers, late helpers and shared commit versions | `pkg/txn/reads/snapshot.blood` |
| `model_marker*.blood` | [Unknown commits](../docs/transactions.md#unknown-commits): the marker, the fence and the sweeper, wherever the original commit lands | `pkg/txn/commit/marker.blood` |
| `model_foreign_key*.blood` | [Foreign keys](../docs/transactions.md#foreign-keys): no child without its parent, every answer fits the order of the commits, and nobody is refused without a reason | `pkg/txn/foreign_key.blood` |
| `model_sequence*.blood` | [Sequences](../docs/transactions.md#sequences): no number twice between epoch changes, snapshots follow setval and ALTER, setval then nextval, altered sequences stay private, and nextval never conflicts | `pkg/txn/sequence.blood` |
| `model_lock*.blood` | [Advisory locks](../docs/transactions.md#advisory-locks): no commit under a lock that its session has lost, whoever gets a lock sees what was committed under it, the line is in PostgreSQL's order, one session of each circle fails, and nobody waits for ever | `pkg/txn/locks/lock_rules.blood`, `pkg/txn/reads/snapshot.blood` |

- The command prints one line for each configuration: `PROVED` with the number of states and steps, or the shortest run that breaks a rule. It also
  counts the states of situations that must occur, and fails if one never does. A run that reaches its limit of states counts as not proven.
- `--mistakes` builds in every known mistake, one at a time, and prints the shortest run that goes wrong.
- It needs no server and no cluster, but 7 GB of memory, and up to 15 GB with `--mistakes`. It takes minutes. `blood test` checks small configurations and finds every mistake too.
- The proof holds for the sizes that are printed, such as two or three transactions.

## Unicode tables

`pkg/types/nfkc_table.blood` and `pkg/wire/login/saslprep_table.blood` are generated, so never edit them by hand. To make them again, download their three
sources and run the command:

```
curl --fail --location --create-dirs --output-dir testkit/out/unicode --remote-name-all \
  https://www.unicode.org/Public/16.0.0/ucd/UnicodeData.txt \
  https://www.unicode.org/Public/16.0.0/ucd/CompositionExclusions.txt \
  https://raw.githubusercontent.com/postgres/postgres/REL_18_6/src/common/saslprep.c
testkit/out/testkit unicode-tables
```

The command refuses a file whose SHA-256 is not the one in `unicode_tables.blood`. To move to another version of Unicode or PostgreSQL, change the
checksums there and in [VERSIONS.md](../docs/VERSIONS.md). Take the version of Unicode that PostgreSQL uses.

## Catalog data

`pkg/catalog/data/boot_rows.blood` is generated, so never edit it by hand. `catalog-data` makes it from `third_party/postgres-catalog/`, and
`blood test` fails if it is not what the command writes.

`catalog` creates the database `tenax_catalog` (or `--database`) from `template1`, reads each table that Tenax has rows for, compares every value
byte by byte, and drops the database again. It prints one line for each table. It fails on a difference that `catalog_differences.blood` does not name,
on a row that only Tenax has, and on a reason that no difference is left for. The options `--host`, `--port` and `--user` name the server, as
seen from this computer.

## Counted work

`work/work.toml` says how much work a fixed set of statements does in FoundationDB. `blood test` runs each of them on the simulated store without
faults, with the server's own `Connection`, and fails if a count differs from the file in either direction. Times are not measured, because they
vary too much.

For each scenario it counts:

- **requests:** read versions fetched, reads of a key or a range (every further portion of a range is one), commits of a transaction that wrote or
  added a write conflict, and watches. A transaction that begins at a known version and a read-only commit cost nothing.
- **rounds:** how many answers one after another the program had to wait for. Ten reads asked together are one round, and a read asked while the
  answers of earlier ones are still arriving starts no round of its own until it is waited for.
- **keys_read** and **bytes_read:** the rows and values that were answered, with their keys. A key that was not found counts too.
- **keys_written** and **bytes_written:** each `set`, `clear`, `clear_range` and `mutate`, with its keys, value and operand.

Only the work between the start and the end of a scenario counts. Making the database is not part of any entry.

**A count changed.** The message prints the whole entry, ready to copy.

- A higher count: find the needless trip. If the work is needed, write the new number and add or change the `reason`. A rise needs a `reason` that
  differs from the one the accepted number came with.
- A lower count: write the lower number. From then on it is protected.
- Entries are never removed or renamed. `testkit/out/testkit check-history` compares the versions of the file in Git, oldest first, and names every rise
  without a new `reason` and every entry that is gone.

**Add a scenario.** Run the statement in `work_tests.blood`, take the tally before and after it, and give the result a name of its own. The test
then prints the entry that `work.toml` must get. Assert that the statement succeeded, so that an error cannot look like a cheap statement.

**What it cannot see:**

- Work of background tasks, and of a server's own start and login code that the scenarios do not call.
- Retries, renewals and ranges that a real cluster splits, because the simulated store has no faults and a scenario is over at once.
- Reads that the real client answers from its own memory, such as `\xff/metadataVersion`, count like all others.
- A read whose answer is never taken counts as a request, but none of its keys.

## Why it works this way

**Running wire scripts** (`wire_message.blood`, `wire_script.blood`, `wire_names.blood`, `wire_scram.blood`, `wire_run.blood`, `wire_net.blood`)

- The runner has its own code for messages and does not use `tenax-wire`, because that is what it judges. The same mistake in both would otherwise go
  unnoticed. Only a test uses both: `tenax-wire` must write every recorded reply with the same bytes, read every sent message, and refuse the broken
  ones with PostgreSQL's errors.
- A reply is shown field by field only if writing these fields again gives exactly the bytes that came. If not, it is shown as `Raw` bytes. So two different
  replies never look the same.
- If a reply declares an impossible length, everything up to the end of the connection is one `Raw` reply. PostgreSQL answers clients of protocol 2 that way.
- The recorder takes half a second without a byte as the end of the replies. While a `ReadyForQuery` is still missing, it waits five seconds, so
  a statement may run for a few seconds. Replaying waits for each reply as long as `--timeout` says.
- After the first wrong reply the script ends, and its other steps count as failed, because nobody knows which reply belongs to which message any more.
- At the end of a script each connection is closed from our side, and the server must then close it without another word. This finds
  replies that come too late or too often.
- The recorder runs a script again at once, and fails if the replies are not the same.
- The proof and the server's signature are computed with the SCRAM client of Blood's `pg` package.
- No script sends `GSSENCRequest`. The oracle is built with GSSAPI, so it answers `G` and then expects GSSAPI data, and a server that answers
  `N` cannot be compared with it.

**Real drivers** (`drivers.blood`, `drivers/`)

- PostgreSQL's output is not stored. Both servers are asked in the same run, so a new version of a driver needs no new recording.
- The list of sections is in `drivers.blood`. Without it, a program that stops at the same place on both servers would pass.
- The programs print no process numbers, no times and not the text of `version()`, because these differ on purpose. They write `PORT` instead of the
  port of an error message.
- `libpq` and `psycopg` also print the messages that went over the connection (`PQtrace`), for parameters, pipelines and prepared statements.
- The containers use this computer's network, because Tenax and the oracle listen on `127.0.0.1` only.
- A program that takes longer than 90 seconds is stopped, and its container is removed.

**A PostgreSQL for each run** (`own_oracle.blood`)

- It is a Compose project of its own, so containers, network and volume are never shared. `compose.yaml` stays the only place that says how the server starts.
- It never builds the image, because CI loads a finished one, and a build would not find its layers.
- The process number in the name of the project says whose it is. What belongs to a process that is gone is removed by the next run.
- Two runs may remove the same leftovers at once, and one of them then fails to. That is no error, because the next run looks again.

**A FoundationDB for each run** (`fdb_process.blood`)

- `setpriv` asks the kernel to kill `fdbserver` when the thread that started it ends, so it never outlives a `testkit` that was killed. Blood ends idle
  threads of its pool, so only the main thread may start `fdbserver`, never a forked task.
- A `testkit` that was killed leaves its directory `testkit/out/fdb-<process number>`. The next run removes it.
- Somebody else can take the free port before `fdbserver` does. `fdbserver` then ends, and the run tries another port.

**Load test** (`load*.blood`, `tenax_process.blood`)

- One task drives all clients with non-blocking sockets. A task for each client would measure the test tool, not the server.
- The client states read only what the scenarios need. Like the runner, they do not use `tenax-wire`. A test uses it to check them.
- A refusal counts as "the queue was full" if it came in less than half of `tenax.queue_timeout`, and as "after waiting" otherwise.
- In `overload`, a client waits 10 ms after an answer and 50 ms after a refusal. Clients that ask again at once would take every place in the queue
  that becomes free, and no other client would ever get in.
- The test client cannot see that the server closed a connection while unread data waits. So `slow` counts the server's open files.
- The server's log is read all the time, because a server whose log is not read drops lines.
- In `large`, the test tool makes a message before it starts to measure, and sends the same bytes again. After each 1 MiB, or one call that sends more, it
  looks at the other client. This keeps its own work small, but that work is still part of the measured time.

**One address for clients** (`one_address/`)

- The part that talks to the servers only writes down what happened to each visit. Whether that was right is decided afterwards by functions that touch
  nothing, so tests can hand them wrong records of every kind.
- A scenario also fails if the thing it is about never happened, for example if no statement was still running when the shutdown timeout ended.
- A Docker command takes a while, and nobody knows when in that time it took effect. The bounds hold for every moment between its start and its end.
- The health check decides that a server is gone after several failures, not after one, so a short pause cuts nobody. That is also why the clients of a
  vanished server wait for some seconds.
- A killed container does not refuse connections. Docker removes its network, so there is only silence, as from a vanished server. HAProxy tries another
  server after a short wait. But when it gives a server up, it cuts everybody who belongs to that server at once, also a client whose connection to it is
  still being made. No setting avoids that while the sessions of a silent server are cut. So `kill` and `vanish` allow it at that moment only, and only for
  clients that were not logged in yet. HAProxy's statistics tell when the moment was.
- In `add`, longer sessions run beside the visits. Without them the servers would hold hardly any open sessions, and a server that is flooded would look like
  one that is not.
- HAProxy balances the open sessions, not the new connections. So in `add` the fair share is judged by the open sessions. The share of new connections swings
  by chance, and its wide bounds only show that the new server goes on getting some.
- PgBouncer closes a client's connection if it loses the server connection that runs the client's statement. So in `pool` a lost statement ends its visit
  too, and the bound counts both as one. The client gets the server's `57P01`, or PgBouncer's own `08P01`.

**Faults on a real cluster** (`faults/`)

- Each node is two containers. One runs the process. The other owns the network and stays, so that a killed process comes back with its address, its data
  and the network it had. A node is cut off by wrong entries in the `arp` table, or refusing ones in the `route` table, of these networks. Nothing on this
  computer is changed, and no program is needed that the image of FoundationDB does not have.
- `beacon.py` shows that a cut works. It holds open TCP connections between the node and every other one, and writes down when each line was sent and
  heard. New connections would prove less: a cut may stop them and leave the open ones alone.
- If only one direction is cut, the other one goes quiet too after about one line for each connection, because TCP gets no more receipts. So the open
  direction is judged by the first line after the cut.
- TCP repeats lost packets at growing intervals. The lengths of the cuts are chosen so that connections carry again soon after healing.
- A killed process must be gone, and a frozen one must not run a single time. The kernel counts how often each thread of it ran.
- Between two faults it is enough that FoundationDB serves, has all its processes and can lose one. Before and after a schedule its data must also be whole,
  which it reports much later.
- A writer writes down what it is about to commit before it does. So the record still says what a killed writer had sent, and the checker takes such a
  transaction for one whose outcome nobody knows.
- Each commit of a writer also writes a key with its versionstamp. That is how the checker knows the order of the commits, and whether a transaction landed
  twice. SQL has no such stamp, so every value that an SQL client writes names its errand, and the order follows from who read whose value.
- The commits of the flood are cancelled a few seconds after they were sent. A commit may first wait for a helper that renews its snapshot, and a cancel in
  that time rightly gets `57014`.
- The data is in memory. FoundationDB stops itself if a disk is slow, and the run would show that instead of the faults.

**The simulated store against FoundationDB** (`store_*.blood`)

- Every script has keys of its own, below a prefix of fixed length, so that many can run at once and sizes are the same on both stores.
- Scripts that use the metadata version, the empty key or the end of the user keys run one at a time, because all scripts share these.
- The simulated clock starts 30 seconds late, so that version 1 is too old on both stores. A new cluster counts its versions from about 0, a million
  per second, and accepts a commit at version 1 for its first five seconds. So the command first waits until the cluster has reached version 10,000,000.
- A transaction times out by sleeping longer than its limit. With a very short limit, the real store may already fail in `begin`.
- Shrinking stops after a minute, because it repeats every sleep of a script in real time. The last difference it saw is always printed.
- In the table, a second read and a commit follow each operation, because an error can also show up there.
- Exchanging the two transactions, or the two keys, gives the same order again. Only one of each such group runs.
- The largest transaction is searched on the simulated store. If FoundationDB's limit is another one, the bytes around it differ.

**Scripts from the session model** (`session_scripts.blood`)

- Steps that need tables have scripts of their own, so that a server without tables can pass all the others. Only one statement of the model needs
  tables: an `INSERT` that breaks a deferred foreign key, because the model needs a commit that fails.
- A `_deferred` script is there for the steps that the script without tables cannot take. It repeats other steps only on the way to one of these.
- `VALUES (1), (1 / current_setting('lock_timeout')::int4)` sends a row and then fails. The setting is 0, but PostgreSQL does not know that when it plans
  the statement. With `1 / 0` it would fail before the first row.
- `SET lock_timeout = 0` changes nothing. It stands for the statements that return no rows.
- A step ends only where the model says that the server answers `ReadyForQuery` or closes the connection, so the recorder does not stop in the middle of an
  answer. Where messages are still unanswered and the walk has to leave the connection, it sends `Sync` first.
- Before `Terminate`, a `Flush` is sent if replies may still be waiting in the server, because a server that ends need not send them.
- PostgreSQL 18.6 does not commit at a `Sync` that follows `Execute` and then `Query` or `FunctionCall`, and its connection is broken after that.
  PostgreSQL's manual says that it commits, and the model does. The walk takes such a step last on its connection. If the model says that this commit
  fails, PostgreSQL cannot be asked, and the step is left out. A test says how many are.

**Splitting a script into statements** (`script.blood`)

- It follows psql's own scanner (`psqlscan.l`, `mainloop.c`). The suite runs with `psql -a`, which repeats every line of the
  script except blank ones, so the lines of a statement show which part of the output belongs to it.
- Two statements on one line count as one, because their output cannot be told apart. A psql command in the middle of a
  statement ends a unit too, because it may print something there.
- The expected output is needed to split a script. Data after `COPY ... FROM STDIN` is not repeated, but if the `COPY` itself
  failed, psql reads the same lines as SQL and does repeat them.

**Comparing** (`compare.blood`, `run.blood`)

- Row order is only ignored if the output of a statement is exactly one table in psql's default format, and the number of rows
  matches its footer, or if it begins with the records of psql's expanded format. A record moves as a whole.
- A query has no defined row order if it is a `SELECT` or `VALUES` without a top-level `ORDER BY`, or a change with `RETURNING`
  that is not fed by an ordered query; rows of `COPY table TO`, `COPY (query) TO` and `\copy` to stdout without `ORDER BY` count too.
  `EXECUTE` takes the order of the query it was prepared with; a name that nobody prepared in that file is compared strictly.
  `EXPLAIN`, `FETCH` and text that does not parse are compared strictly.
- A statement that left no trace in either file is not scored: it comes after a `\quit`, or printed nothing under
  `\set ECHO none`. If it does print something, that counts as output of the statement before it and still fails the file.
- The best of several expected files is the one with the most matching statements, not the fewest failures. Some are much
  shorter, and a test that printed nothing would otherwise be scored against the shortest.
- Files are compared as bytes, because one test is not UTF-8.
- Percentages are rounded down, so only a full score reads 100.0%.

**Running** (`psql.blood`, `suite.blood`, `main.blood`)

- The script and the output are files in the container, not pipes. A program started by a test could otherwise read the rest
  of the script.
- The database is dropped with `FORCE`, because a test that timed out earlier may still be running on the server.
- The limit outside the container is a little longer than the one inside, which gives the better message.
- Scripts in no schedule run last, one at a time. `resultmap` is not read, because it only has entries for Windows.
- The self-test runs once against port 1, where no server listens, so nothing may pass.
- `max_prepared_transactions` is 3 on the oracle, not 2 as under `pg_regress`. The specs `prepared-transactions` and
  `prepared-transactions-cic` need it. They are in no schedule, because PostgreSQL's own servers do not allow that many.
- The database must be called `isolation_regression`, because one spec grants rights on it by name.

**Serial orders** (`serial.blood`)

- The steps of a committed transaction run together, in the order they had. A single statement outside a transaction counts as one of its own.
- The orders always run on the oracle, also when another server is tested. The check so never relies on the server it judges.
- After a conflict, a session may only be told that its transaction is aborted. Anything else it prints is a `problem`.
- Notices belong to no step, because `isolationtester` prints them before the line of the step that caused them.
- It reads specs of a simple form only: one step per line, all transactions of a permutation at the same level, sessions that are one statement or
  one transaction, and a session `final` with one step at the end. PostgreSQL's own specs do not have it, so the check does not run on them.

**Auditing** (`audit.blood`, `features.blood`, `tags.blood`)

- The signatures of PostgreSQL's functions, operators and catalog columns come from the oracle. If every signature of a name
  involves a type outside Tier A, the name belongs to that type's feature.
- Signature lines are `function|NAME|TYPE,...` or `column|TABLE COLUMN|TYPE`. The name of an operator may itself contain `|`.
- A statement that is expected to fail is not reported as unclassified, because a missing type may be what it tests.
- The value of an option, such as `off`, parses as a type name, but does not count as a type.
- A test may define its own `=`. Later uses of `=` still mean PostgreSQL's.
- libpg_query leaves out fields with their default value. For most objects, `RenameStmt.relationType` holds a default without
  meaning, so it is ignored.

## Files to know

- Code is sorted by topic: `regression/` runs and compares PostgreSQL's tests, `wire_runner/` runs wire scripts, and `load/`, `store/`, `models/`, `order/`,
  `passwords/`, `queries/`, `replay/`, `apps/`, `serve/`, `cluster/`, `locks/`, `one_address/`, `faults/` and `tables/` belong to the commands above. `store/` also has the code of `testkit txn`.
- `tiers.toml`: which tier each test is in, which files are the core files and how many core statements they have. Only the owner may change it.
- `features.toml`: which PostgreSQL feature belongs to which tier. `audit` reads it.
- `passed/` and `given_up.toml`: the statements that [may not go backwards](#no-statement-goes-backwards), and those that the owner allowed to.
- `waiting.toml`: the covered core files and the core statements that do not pass yet, with their milestone.
- `selftest/`: a small suite whose expected files are wrong on purpose, and the verdicts that must come out.
  `selftest/isolation/` is the same for the isolation suites, and `selftest/wire/` for the wire scripts.
- `hermitage/`: the Hermitage scenarios. `isolation/`: the isolation tests of PostgreSQL and YugabyteDB, adapted for Tenax.
- `tenax_isolation.toml`: which of PostgreSQL's own isolation tests run on Tenax, and what the others wait for.
- `wire/`: our own wire scripts.
- `apps/`: the [recorded applications](#recorded-applications), with the recordings in `recordings/`, the passed identities in `passed/`, and `record.py`, which records Gitea and Keycloak.
- `work/`: the [counted work](#counted-work) of fixed statements, and `work/work.toml` with the numbers.
- `conflicts.toml` and `conflicts.blood`: the `40001` conflicts that the replay, the orders and the adapted isolation tests may see, and what to do when a count changes.
- `tenax_wire.toml`: the wire scripts that Tenax does not pass completely yet, why, and the milestone after which they can pass.
- `drivers/`: the programs that use real drivers, and the image for them.
- `foundationdb.sha256`: the checksums of `fdbserver` and `fdbcli`, which are the version of the client in `pkg/fdb-ffi/`.
- `oracle/Dockerfile`: the PostgreSQL image, with the helper library, locales and `isolationtester`. `oracle/scram.sh` adds the logins with a password.

To move to another PostgreSQL version, replace `third_party/postgres-regress/`, `third_party/postgres-isolation/` and
`third_party/postgres-catalog/`, change the version and checksums in `oracle/Dockerfile`, `drivers/Dockerfile` and `psql.blood`. PostgreSQL's
`COPYRIGHT` file belongs into each of these directories. Then change the version in `wire_run.blood` and `wire_tenax.blood`, record all wire scripts
again, read what changed in them, run `testkit/out/testkit` with `catalog-data`, `catalog`, `settings-table` and `zone-abbreviations`, and run
`testkit/out/testkit list-vendored`. The lists in `passed/` hold line numbers of the old scripts, and Git's history keeps asking for them. So give
the lists of the new version a directory of their own (`PASSED` in `passed.blood`), and check that they hold as many statements as the old ones.
