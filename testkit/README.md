# tenax-testkit

Measures how close a server is to PostgreSQL 18.6, by running PostgreSQL's own regression tests
against it.

## Set up

You need Linux on x86-64, [Blood](https://github.com/anomalyco/blood) 0.0.22, Clang 16 or newer, `make`,
`curl`, `diff` and Docker with Compose. Run everything from the root of the repository.

1. Build `libpg_query` once, as [parser-ffi/README.md](../parser-ffi/README.md) says.
2. Download the Blood packages in `package.lock`: `blood pkg fetch`
3. Build the runner: `blood build testkit.main -o testkit/out/testkit`
4. Start PostgreSQL and psql: `docker compose up --build --detach --wait oracle psql`

## Run

| Command | What it does |
|---|---|
| `testkit/out/testkit run` | Runs every test, one at a time |
| `testkit/out/testkit run --parallel` | Runs the tests in groups, as PostgreSQL does |
| `testkit/out/testkit run test_setup boolean` | Runs only these. Most tests need `test_setup` first |
| `testkit/out/testkit self-test` | Shows that the runner fails when it must |
| `testkit/out/testkit check-vendored` | Checks that no vendored test was changed, added or deleted |
| `testkit/out/testkit audit` | Lists the features each test needs, in `docs/audit/regression-features.md` |
| `testkit/out/testkit audit join` | Shows them for one test, with line numbers |
| `testkit/out/testkit audit-log FILE` | Lists the features the statements in a PostgreSQL log need |

`run` succeeds if every test passes in order-aware mode, or with `--strict` if every byte is the same. To
test another server, use `--host`, `--port` and `--user`; the address is as seen from the `psql`
container. It drops and creates the database `regression` on that server.

After a run that was interrupted, or whose server crashed, start with an empty server: run
`docker compose down --volumes` and step 4 again. Roles and tablespaces are not part of a database, so they stay behind
and make the next run fail.

The results are in `testkit/out/` (or where `--out` says):

| File | Contents |
|---|---|
| `scoreboard.md` | Pass rates per tier, and the tests that failed |
| `scoreboard.json` | The same for every test, with the lines of each failed statement |
| `regression.diffs` | Expected and actual output side by side, as from `diff` |
| `results/` | What psql printed |

When you are done: `docker compose down --volumes`

## How it decides

- psql runs with the flags, settings and environment of PostgreSQL's own runner, `pg_regress`.
- A test may have several expected files, as in PostgreSQL. Any of them will do.
- **Strict** means the output is the same byte for byte.
- **Order-aware** also accepts rows in another order, but only in a query without `ORDER BY` at the top,
  and only if everything else is the same. PostgreSQL's parser says which queries those are. When in
  doubt, the comparison is strict.
- A test always fails if psql fails, is killed or takes too long, even if the output looks right.
- The runner refuses to start if a vendored file is not as PostgreSQL released it.
- `ledger.toml` lists differences the owner has accepted. They are counted and shown, but still count as
  failures.

## Why it works this way

**Splitting a script into statements** (`script.blood`)

- It follows psql's own scanner (`psqlscan.l`, `mainloop.c`). The suite runs with `psql -a`, which repeats every line of the
  script except blank ones, so the lines of a statement show which part of the output belongs to it.
- Two statements on one line count as one, because their output cannot be told apart. A psql command in the middle of a
  statement ends a unit too, because it may print something there.
- The expected output is needed to split a script. Data after `COPY ... FROM STDIN` is not repeated, but if the `COPY` itself
  failed, psql reads the same lines as SQL and does repeat them.

**Comparing** (`compare.blood`, `run.blood`)

- Row order is only ignored if the output of a statement is exactly one table in psql's default format, and the number of rows
  matches its footer.
- A query has no defined row order if it is a `SELECT` or `VALUES` without a top-level `ORDER BY`, or a change with `RETURNING`
  that is not fed by an ordered query. `EXPLAIN`, `FETCH`, `EXECUTE` and text that does not parse are compared strictly.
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

- `tiers.toml`: which tier each test is in. Only the owner may change it.
- `features.toml`: which PostgreSQL feature belongs to which tier. `audit` reads it.
- `selftest/`: a small suite whose expected files are wrong on purpose, and the verdicts that must come out.
- `oracle/Dockerfile`: the PostgreSQL image, with the helper library and locales the tests need.

To move to another PostgreSQL version, replace `third_party/postgres-regress/`, change the version and
checksums in `oracle/Dockerfile` and `psql.blood`, and run `testkit/out/testkit list-vendored`.
