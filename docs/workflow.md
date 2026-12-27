# Workflow

How work is split, checked, committed and approved, and the rules for CI.

## When a document changes

**A document changes only when a decision, a rule or something users see changes.** Most changes to code touch no document.

* **Never written down:** test results and numbers, dates, commits, progress, and what a reader can see in the code or in a workflow file. CI has the results, and Git the history. The one exception is [benchmarks](benchmarks/README.md): the result of every run is kept, so that the trend shows.
* **Before you add a sentence,** ask whether the next ordinary change to the code would make it wrong. If so, leave it out.
* **What belongs in a document:** how something is designed and why, traps that the code cannot show, and how to run things.
* **The [plan](plan/README.md)** changes when a criterion is met, which ticks its box, and when the owner decides something.
* **An open bug** that is not fixed at once becomes a GitHub issue. A failure that was fixed lives on as a regression test.
* **An idea for later** goes under "To decide with the owner" in the file of its milestone.

## Working agreement

* **Coordination:** One orchestrator splits the work and integrates the results. Each worker gets its own Git worktree and a brief that names the files it may change; no two workers change the same file at the same time. The orchestrator reads every change in full and runs the checks itself before merging it; a worker's report is not proof. Every brief that touches Blood code tells the worker to load the `blood` skill first, and every brief that changes behaviour tells it to load and follow the `tdd` skill. The orchestrator sends back work whose tests were never shown to fail.
* **Removing a worktree:** Whoever removes one deletes its store in Blood's cache in the same step, because Blood never does. `grep -l '"physical_path":"/path/of/the/worktree"' ~/.cache/blood/v1/ws/*/origin` finds it, and the folder of that file goes. Containers and images that only this worktree used go too, but nothing that belongs to another project.
* **Small, atomic changes:** One behavior or bug fix per change, always paired with shrinking PBT or `bt1_` DST regression tests.
* **Commits:** The owner has given standing permission for the main session to commit and push each change to `main` once it has verified it. Orchestrators and workers never commit.
* **Owner decisions:** Work stops at the [gates of the plan](plan/README.md#when-the-owner-approves) until the owner approves. Between them the main session decides what is next, and shows each part when it is done. Accepted [decision records](decisions/README.md) are locked: only the owner accepts, replaces or rejects one, and nothing may be built on a proposed one. Ledger entries, statements that are given up, tier changes and dependency changes always need the owner too. The [weekly Blood upgrade](choices.md#weekly-blood-upgrade) is the one exception.
* **Weekly Blood upgrade:** A separate change that updates the `toolchain` pin in `workspace.blood`, `docs/VERSIONS.md`, and the vendored skill with its version in `AGENTS.md`, then runs every gate. If anything fails and cannot be adapted, keep the old pin and write the problem into [blood-problems.md](blood-problems.md). This is also the time to try the known problems there again. Nothing is reported upstream without the owner's permission.
* **Sweeps of the whole codebase:** The `swarm-review` skill sends many cheap reviewers through the code and reports only what was verified. It is useful before a milestone gate, when enough new code has built up. Its reports stay out of the repository.
* **Lanes:** The [plan](plan/README.md#what-can-run-at-the-same-time) says which parts may run at the same time. At most three lanes, because the main session reads every change in full.
  * `tenax-types`, `tenax-builtins`, `testkit` and the regression climbs of Milestones 6 and 13.4 split well between agents. `tenax-storage`, `tenax-txn` and `tenax-catalog` are shared foundations: only one lane at a time changes each of them.
  * In the binder, planner and executor, each statement, operator and join has a file of its own, so that two lanes meet only in short lists.
  * A change to an interface that another lane uses goes to `main` first, alone and small.
  * Lanes give their work to `main` in small finished pieces and take over `main` often. A piece that waits long meets more conflicts.
  * Load tests, benchmarks and fault tests on a real cluster run one at a time on the development machine.

## CI

Record: [public repository, hosted CI](choices.md#public-repository-hosted-ci)

The files in `.github/workflows/` say what runs. These rules hold for them:

* **Only GitHub-hosted runners.** The repository is public, so **never register a self-hosted runner on it**: pull requests from strangers could run code there.
* **Everything runs on every push, in a small size:** type checks and lints, all Blood tests with fixed seeds, the milestone's regression tier, and the comparisons with real servers (PostgreSQL, FoundationDB, the drivers).
* **Keep it short.** The slowest path decides how long a push takes. Put a new check into a short job, and what takes more than a minute into the nightly run, unless a decision record wants it on every push.
* **No skipped tests.** CI fails if a test is switched off with `@skip` or left out by `@target`, because `blood test` also succeeds when every test is skipped. Switching one off needs the owner ([no skipped tests](choices.md#no-skipped-tests)).
* **No statement goes backwards, and no change adds needless trips to FoundationDB** ([climbing with agents](testing.md#climbing-with-agents)). A change that makes statements pass also commits [their lists](../testkit/README.md#no-statement-goes-backwards).
* **Builds:** `tenax` is built as it is shipped. `testkit` is a development build, because it mostly waits for servers and builds in less than half the time.
* **Caches** hold only what is downloaded or built from pinned sources, under keys made of those pins. Test results and Blood's store are never cached, so every run really runs every test.

### Checking a change

**Normal tests run on the development machine, heavy ones in CI.** `blood check`, `blood lint` and `blood test --skip-tag simulation` with the seeds in the test files run locally before a push; when a change touches what the simulations cover (transactions, the catalog's cache, the server cluster), run that package's simulations with `blood test --tag simulation pkg/NAME`. CI runs everything, simulations included, on every push. Suites that need containers, and long runs with random input, such as many seeds or everything the nightly run does, run only in CI.

**Nobody waits for CI.** The main session pushes a verified change straight to `main` and goes on with the next one. If the change touches the store, transactions or a comparison with a real server, it also starts the large sizes: `gh workflow run nightly.yaml --ref main`. When a run fails, the repair comes before other work. A part counts as done, and is shown to the owner, only when both runs pass on its last commit.

A planted mistake that only a real server can show gets a branch of its own, which never goes to `main`. Containers are used locally only for something quick, such as asking PostgreSQL about one statement or replaying one token. An orchestrator that needs such a suite says so in its report, because only the main session pushes.

### The nightly run

`.github/workflows/nightly.yaml` runs the large sizes every night on `main`, or by hand with `gh workflow run nightly.yaml --ref main`.

* The number of the run is the seed, so every night draws other input. The log of each step shows it as `SEED`, and the same seed shows a failure again.
* All Blood tests run again [with new seeds](testing.md#new-seeds-every-night). If one fails, the log ends with the command that repeats the run on any machine. A broken rule also shows its `bt1_` token.
* A failure found at night gets a regression test like any other bug. Do not start the run again until it passes.

### Before each milestone gate

What is too heavy for hosted runners is run by hand on the development machine. The owner gets the results when asked to approve the milestone.

* The large [load test](../testkit/README.md#load-test) and the large [comparison of the stores](../testkit/README.md#the-simulated-store-against-foundationdb).
* arm64: `gh workflow run arm64.yaml --ref main`.
* Later, long chaos runs on real clusters and long simulations in `fdbserver`.

## Sources

* Parallel Coding Agents & Oracle-Driven Engineering: https://www.anthropic.com/engineering/building-c-compiler
