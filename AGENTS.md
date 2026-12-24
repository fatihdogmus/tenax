# Tenax agent instructions

Tenax is a stateless, PostgreSQL-compatible SQL engine on FoundationDB, written in Blood.

> **Test first, always.** Before you add or change behaviour or fix a bug, load the `tdd` skill and follow it: write the
> test, **see it fail for the right reason**, and only then write the code. If your harness has no skill tool, read
> `.agents/skills/tdd/SKILL.md`. This holds for every agent, subagents included. Only pure refactors, renames, documents
> and configuration are exempt.

> **Read lazily.** Do not read every document up front. Open one when your task touches its topic. **If you change
> something a document covers, you must read that document first.**

> **Keep documents current.** Update a document only when a change affects a lasting rule, design, interface or workflow,
> and prefer an existing document to a new one. This file holds only what every task needs.

> **Keep one-off content out.** Task reports, test output and temporary findings belong in the conversation. What an
> investigation taught us goes to `docs/decisions/`, and current test numbers go to `docs/STATUS.md`.

## Documents

| Topic | Document | Read when | Contents |
|---|---|---|---|
| **Plan** | [docs/PLAN.md](docs/PLAN.md) | Starting, finishing or reviewing milestone work. Read the goals and your own milestone only. | Goals, phases, non-goals, milestones with exit criteria, known risks |
| **Architecture** | [docs/architecture.md](docs/architecture.md) | Adding a package, moving code between packages, or changing what a package depends on | System model, life of a statement, packages and their jobs, FFI isolation, security and deployment (D17) |
| **PostgreSQL compatibility** | [docs/postgres-compatibility.md](docs/postgres-compatibility.md) | Changing the parser, types, built-in functions, collations, error messages or the PostgreSQL version | D1, D2, D3, D11, D13 |
| **FoundationDB** | [docs/foundationdb.md](docs/foundationdb.md) | Calling FoundationDB, or writing anything that waits, reads in parallel or can meet a limit | Limits and guarantees, client strategy and the thread rule (D18) |
| **Storage** | [docs/storage.md](docs/storage.md) | Changing keys, row encoding or indexes | Key layout (D4), codecs (D5), index families (D16) |
| **Transactions** | [docs/transactions.md](docs/transactions.md) | Changing transactions, savepoints, locking clauses, `COPY`, retries, commit handling or sequences | D6, D7, D9 |
| **Catalog and DDL** | [docs/catalog.md](docs/catalog.md) | Changing the catalog, its cache, DDL or schema changes | Schema fencing (D8), online DDL (D15) |
| **Execution** | [docs/execution.md](docs/execution.md) | Changing the planner or an operator | D10 |
| **Testing** | [docs/testing.md](docs/testing.md) | Writing or changing any test, simulation, fuzzer or the regression runner | Property tests and simulation (D12), comparison modes (D14), tiers, ledger, the nine layers |
| **Regression runner** | [testkit/README.md](testkit/README.md) | Setting up a checkout, running or debugging PostgreSQL's tests, checking a statement against PostgreSQL, or moving to another PostgreSQL version | Setup, commands, results, how a test passes or fails |
| **Parser library** | [parser-ffi/README.md](parser-ffi/README.md) | A build fails because `libpg_query` is missing, or its version changes | How to build `libpg_query` |
| **Test audit** | [docs/audit/tier-a-dependencies.md](docs/audit/tier-a-dependencies.md) | Planning which features a milestone needs, working on `test_setup`, or proposing a tier change | Tier split and its reasons, hidden needs of the Tier A tests. [Counts for every test](docs/audit/regression-features.md) are generated |
| **Application audit** | [docs/audit/application-sql.md](docs/audit/application-sql.md) | Working on arrays, locking clauses, JDBC metadata or Milestone 7 | What Gitea and Keycloak really send, and what Phase 1 lacks for them |
| **Workflow** | [docs/workflow.md](docs/workflow.md) | Splitting work, committing, changing CI or dependencies, or upgrading Blood | Commits, owner decisions, CI gate, weekly upgrade |
| **Versions** | [docs/VERSIONS.md](docs/VERSIONS.md) | Adding, upgrading or looking up a dependency, image or CI action | Every exact pin and where it is written |
| **Status** | [docs/STATUS.md](docs/STATUS.md) | Starting a milestone, and after every merge to update it | Current test numbers, ledger size, open owner decisions |
| **Benchmarks** | [docs/BENCHMARKS.md](docs/BENCHMARKS.md) | Running, adding or reporting a benchmark | Rules, workloads, published numbers, performance under faults |
| **Findings** | [docs/decisions/](docs/decisions/) | Touching FDB callbacks (0001), parser linking (0002), simulation speed (0003), the `fdbserver` simulator (0004) or anything from CockroachDB (0005) | What was tried, what was measured, and what follows from it |
| **After v1.0** | [docs/future/](docs/future/) | Changing an interface these depend on | [Long transactions](docs/future/long-transactions.md), [extensions](docs/future/extensions.md) |

**Decisions D1 to D18 are locked.** The table shows where each one is. If one looks wrong or blocks you, write down why in
`docs/decisions/`, stop, and raise it with the owner.

## Rules for every change

- **Test with properties and simulation.** If a general rule can be stated, test it with generated input, not only
  with examples. Anything concurrent or stateful must run in deterministic simulation. See
  [docs/testing.md](docs/testing.md).
- **Say how each test failed.** When you report a change, name its new tests and the failure you saw before the code
  existed. If you may not run tests, say how each one should fail. A change without this is not finished.
- **Real PostgreSQL is the oracle.** When behaviour is unclear, run the statement against the pinned PostgreSQL container
  and match its output, error message, detail, hint and SQLSTATE exactly.
- **Never modify expected test output.** Files from PostgreSQL's regression suite are frozen, and CI fails if one changes.
- **Never special-case a test.** No branching on test file names, query text, suite table names or expected values. Fix the
  general behaviour.
- **Every bug fix adds a regression test that fails before the fix:** a shrinking property test or a `bt1_` replay token.
- **Keep FFI and `std.Unsafe` isolated.** Only the packages listed in [docs/architecture.md](docs/architecture.md#packages)
  may declare `ffi`.
- **Check versions before pinning them,** and record exact pins in `docs/VERSIONS.md`.
- **No AGPL, GPL or source-available code.** Read such projects for ideas only. Code ported from PostgreSQL keeps its
  copyright header and gets an entry in `NOTICE`.
- **Record choices that are not obvious** as a short document in `docs/decisions/NNNN-title.md`: context, decision,
  consequences.
- **No time estimates** in any document.

## Keep it simple

- Make it work, make it right, make it fast, in that order.
- Choose the simplest design that meets the current milestone. No speculative options, wrappers or abstractions.
- Create a package, file or document only when it has real content.
- Keep one current code path. When you replace something, delete the old one in the same change.
- Handle failures that can really happen. Do not add guards for states that cannot occur.

## No comments in code

- **Do not write comments in code,** tests included: no `//`, no `///`, no `/* */`. Remove any that you generated. Say it
  with names, types, small functions and test names. A reason that code cannot show goes to `docs/`.
- Two exceptions: `///` lines that a program prints, such as the help text of a `cli.Command`, and copyright headers of
  ported code.
- Configuration files (TOML, YAML, Dockerfiles) may have comments. Leave comments that your change does not touch.

## Command output

- **Never shorten, filter or hide the output of a command you run.** No `| tail`, `| head`, `| grep`, `| sed`, `| awk`, no
  `2>/dev/null` and no `|| true`. They hide errors, and the exit status you see is that of the last command in the pipe.
- **Never send it to a file yourself** (`>`, `>>`, `tee`), not even for long or background commands. If your harness saves
  long output to a file, search that file with its read and search tools.
- For less output, use the command's own options, such as a test name or `--quiet`, as long as they do not hide errors.

## Blood code

- **Before you create, edit or review any `.blood` file (including `package.blood` and
  `workspace.blood`), load the `blood` skill.** Use the skill tool with id `blood`, or read
  `.agents/skills/blood/SKILL.md` if your harness has no skill tool. Do this once per session,
  and in every subagent that touches Blood code.
- Blood is pre-alpha and changes often. Trust the skill, `blood guide <topic>` and
  `blood map --sig '<pattern>'` over what you remember about the language.
- After editing, run `blood test`. Before you finish, run `blood check` and `blood lint`.
- **When Blood blocks you,** work around it (a small C shim inside an existing FFI package is fine), write a minimal
  reproducer for an upstream report, and record it in `docs/decisions/`. Blood takes no outside pull requests, and we do
  not maintain a fork. If there is no workaround, stop and raise it with the owner.

## Updating the skill

`.agents/skills/blood/` is copied from `skills/blood/` in https://github.com/anomalyco/blood at tag
`v0.0.22` (MIT, see its `LICENSE`), without the three compiler-repo maintenance scripts. Don't edit
it by hand. When the Blood toolchain version changes, copy the skill again from the matching tag and
update the version here.

## Working in this repository

- Only the main session commits and pushes, after checking the change. Orchestrators and workers never commit.
- Never add a line that credits an AI or a tool to a commit, issue, comment or file.
- Move and rename tracked files with `git mv`.
- Work stops at the end of each milestone until the owner approves the next one.
