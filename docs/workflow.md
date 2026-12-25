# Workflow

How work is split, checked, committed and approved, and what CI runs.

## Working agreement

* **Coordination:** One orchestrator splits the work and integrates the results. Each worker gets its own Git worktree and a brief that names the files it may change; no two workers change the same file at the same time. The orchestrator reads every change in full and runs the checks itself before merging it; a worker's report is not proof. Every brief that touches Blood code tells the worker to load the `blood` skill first, and every brief that changes behaviour tells it to load and follow the `tdd` skill. The orchestrator sends back work whose tests were never shown to fail.
* **Small, atomic changes:** One behavior or bug fix per change, always paired with shrinking PBT or `bt1_` DST regression tests.
* **Commits:** The owner has given standing permission for the main session to commit and push each change to `main` once it has verified it. Orchestrators and workers never commit.
* **Owner decisions:** Work stops at the end of every milestone until the owner approves. Accepted [decision records](decisions/README.md) are locked: only the owner accepts, replaces or rejects one, and nothing may be built on a proposed one. Ledger entries, tier changes and dependency changes always need the owner too. The [weekly Blood upgrade](choices.md#weekly-blood-upgrade) is the one exception.
* **Weekly Blood upgrade:** A separate change that updates the `toolchain` pin in `workspace.blood`, `docs/VERSIONS.md`, and the vendored skill with its version in `AGENTS.md`, then runs every gate. If anything fails and cannot be adapted, keep the old pin and write the problem into [blood-problems.md](blood-problems.md). Nothing is reported upstream without the owner's permission.
* **Sweeps of the whole codebase:** The `swarm-review` skill sends many cheap reviewers through the code and reports only what was verified. It is useful before a milestone gate, when enough new code has built up. Its reports stay out of the repository.
* **Concurrency lanes:** `tenax-builtins`, `tenax-types`, and Milestone 6 / Milestone 13 regression climbs parallelize cleanly across agents. `tenax-storage`, `tenax-txn`, `tenax-catalog`, and `tenax-binder` are shared foundations and must be modified serially.
* **Status hygiene:** Update `docs/STATUS.md` after every merge with current scoreboard numbers, ledger size, decision records with status `proposed`, and active `bt1_` replay-seed regressions.

## CI

Record: [public repository, hosted CI](choices.md#public-repository-hosted-ci)

* **CI:** The repository is public and uses only GitHub-hosted runners: the gate below on every push, the [nightly run](#the-nightly-run), and arm64 before each milestone gate. **Never register a self-hosted runner on this repository**, because pull requests from strangers could run code on it. Suites too heavy for hosted runners (long real-cluster chaos runs, long `fdbserver` simulations) are run by hand on the development machine before each milestone gate, with results recorded in `docs/STATUS.md`.
* **Keep the gate short:** One job builds the programs, another runs the Blood tests, and the jobs that need the programs run at the same time. The slowest path decides how long the gate takes. Put a new check into a short job, and what takes more than a minute into the nightly run, unless a decision record wants it on every push. The steps that several jobs share are in `.github/actions/`.
* **Builds in CI:** `tenax` is built as it is shipped. `testkit` is a development build, because it mostly waits for servers and builds in less than half the time.
* **CI cache:** CI caches what it downloads or builds from pinned sources, under keys made of those pins: Blood, its packages, `libpg_query`, FoundationDB's client library, the PostgreSQL image and the image of the drivers. It never caches test results or Blood's store, so every run really runs every test.
* **Mandatory pre-merge CI gate:**
  1. Blood incremental typecheck, `linear` check, and `@budget` checks.
  2. All Layer 1–4 PBT and `pkg/verify` suites (including fixed-seed stateful `SimKvStore` conformance and metamorphic planner PBT once unlocked).
  3. Current milestone's PostgreSQL regression tier. PostgreSQL itself runs the whole suite in parallel on every push, and one test at a time every night.
  4. Fixed-seed `std.Tape` differential SQL fuzz budget.
  5. Fixed-seed Blood multi-node DST partition pack (plus all committed `bt1_` regression tokens).
  6. From Milestone 3: no statement goes backwards, and no needless trips to FoundationDB ([climbing with agents](testing.md#climbing-with-agents)).
  7. No skipped tests: CI fails if a test is switched off with `@skip` or left out by `@target`, because `blood test` also succeeds when every test is skipped. Switching one off needs the owner ([no skipped tests](choices.md#no-skipped-tests)).
  8. The program `tenax` passes the wire scripts over a socket as listed, and the small [load test](../testkit/README.md#load-test).
  9. The five [real drivers](../testkit/README.md#real-drivers) get the same answers from `tenax` as from PostgreSQL.
  10. The simulated store gives the same answers as a real FoundationDB in a container, in the [small comparison](../testkit/README.md#the-simulated-store-against-foundationdb).
  11. The [orders of two transactions](../testkit/README.md#orders-of-two-transactions) give the same answers as a real FoundationDB in a container, in `testkit txn --small`.
* **Before each milestone gate,** run the large load test on the development machine (`testkit/out/testkit load --tenax testkit/out/tenax`), and write its numbers into `docs/STATUS.md`. It needs about 12 GB of free memory and takes about three minutes. Run the [large comparison of the stores](../testkit/README.md#the-simulated-store-against-foundationdb) too.
* **arm64,** also before each milestone gate: `.github/workflows/arm64.yaml` builds Tenax on GitHub's arm64 runners and runs the tests, the wire scripts against `tenax` and the small load test. A person starts it, on the Actions page or with `gh workflow run arm64.yaml --ref main`. Then write into `docs/STATUS.md` which commit passed.

The layers are listed in [testing.md](testing.md#the-nine-layers).

### The nightly run

`.github/workflows/nightly.yaml` runs every night on `main`, or by hand with `gh workflow run nightly.yaml --ref main`:

| Check | More than on every push |
|---|---|
| [Simulated store against FoundationDB](../testkit/README.md#the-simulated-store-against-foundationdb) | The full size: 4,000 random scripts, all 131,943 orders and 200 rounds |
| [Orders of two transactions](../testkit/README.md#orders-of-two-transactions) | All 183,473 orders |
| [Proofs](../testkit/README.md#proofs) | The large models and every planted mistake |
| [Simulation of transactions](testing.md#the-tests-of-transactions) | 100 seeds other than the 0 to 7 of `blood test` |
| [Sort order](../testkit/README.md#sort-order) | 20,000 values for each type and form instead of 2,000 |
| [Passwords](../testkit/README.md#passwords) | Every code point in three passwords |
| PostgreSQL's regression tests | One at a time |

- The number of the run is the seed, so every night draws other input. The log of each step shows it as `SEED`, and the same seed shows a failure again.
- A failure found at night gets a regression test like any other bug. Do not start the run again until it passes.
- The simulation of transactions draws new input at night: `blood test txn/simulation_tests.blood --seeds` starts from `SEED`. The property tests of `blood test` do not draw new input at night yet, because their seeds are written in the code. [Milestone 2](PLAN.md) changes that.

## Sources

* Parallel Coding Agents & Oracle-Driven Engineering: https://www.anthropic.com/engineering/building-c-compiler
