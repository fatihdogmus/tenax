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

## Files to know

- `tiers.toml`: which tier each test is in. Only the owner may change it.
- `features.toml`: which PostgreSQL feature belongs to which tier. `audit` reads it.
- `selftest/`: a small suite whose expected files are wrong on purpose, and the verdicts that must come out.
- `oracle/Dockerfile`: the PostgreSQL image, with the helper library and locales the tests need.

To move to another PostgreSQL version, replace `third_party/postgres-regress/`, change the version and
checksums in `oracle/Dockerfile` and `psql.blood`, and run `testkit/out/testkit list-vendored`.
