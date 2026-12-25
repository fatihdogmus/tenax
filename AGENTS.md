# Tenax agent instructions

Tenax is a stateless, PostgreSQL-compatible SQL engine on FoundationDB, written in Blood.

> **Test first, always.** Before you add or change behaviour or fix a bug, load the `tdd` skill and follow it: write the
> test, **see it fail for the right reason**, and only then write the code. If your harness has no skill tool, read
> `.agents/skills/tdd/SKILL.md`. This holds for every agent, subagents included. Only pure refactors, renames, documents
> and configuration are exempt.

> **Read lazily.** Do not read every document up front. Open one when your task touches its topic. **If you change
> something a document covers, you must read that document first.** Of the decision records, read the index and open only
> the ones your task touches.

> **Most changes touch no document.** A document changes only when a decision, a rule or something users see changes.
> **Never write down** results, test numbers, dates, commits, progress, or what the code already says: they belong in the
> conversation, in CI and in Git. If the next ordinary change to the code would make a sentence wrong, leave it out. What we
> decided goes to the plan or a topic document, and only a major design decision to `docs/decisions/`, with its
> measurements in `docs/decisions/evidence/`. This file holds only what every task needs.
> [More](docs/workflow.md#when-a-document-changes)

## Documents

| Topic | Document | Read when | Contents |
|---|---|---|---|
| **Decisions** | [docs/decisions/README.md](docs/decisions/README.md) | Asking why something is as it is, questioning a major choice, meeting an old D number, and **always before adding a decision record** | Index of all decision records by topic, replaced and rejected ones included, what deserves a record, and the rules for writing one |
| **Other choices** | [docs/choices.md](docs/choices.md) | Questioning a licence, a version, the order of the plan, an application, a benchmark or a way of working, and before copying anything from another project | What the owner chose outside design, architecture and verification, why, and what was turned down |
| **Plan** | [docs/plan/README.md](docs/plan/README.md) | Starting, finishing or reviewing milestone work. Read this page and the file of your own milestone only. | Goal, all milestones and which are done, what is not built. One file per milestone, or per part of a large one, with its tasks and exit criteria, plus [phase gates](docs/plan/phase-gates.md) and [risks](docs/plan/risks.md) |
| **Architecture** | [docs/architecture.md](docs/architecture.md) | Adding a package, moving code between packages, or changing what a package depends on | The whole system in one page, life of a statement, packages and their jobs, FFI isolation, security and deployment |
| **PostgreSQL compatibility** | [docs/postgres-compatibility.md](docs/postgres-compatibility.md) | Changing the parser, types, built-in functions, collations, error messages or the PostgreSQL version | Parser, catalog data, versions, collations, errors |
| **FoundationDB** | [docs/foundationdb.md](docs/foundationdb.md) | Calling FoundationDB, or writing anything that waits, reads in parallel or can meet a limit | Limits, the two clients, the thread rule, the capability `KvStore` and its rules, what surprised us, and what an overloaded server refuses |
| **Server** | [docs/server.md](docs/server.md) | Changing the program `tenax`: its options, limits, log, queue, shutdown, health check, or anything in `server/` that touches a socket or a task | How to start it, every setting with its default, tasks, life of a connection, what each limit does |
| **Storage** | [docs/storage.md](docs/storage.md) | Changing keys, row encoding or indexes | Key layout, key and row encoding, changing a stored format, index families |
| **Transactions** | [docs/transactions.md](docs/transactions.md) | Changing transactions, savepoints, locking clauses, `COPY`, retries, commit handling or sequences | Isolation, row locks, foreign keys, automatic retry, `COPY`, savepoints, unknown commits, sequences |
| **Catalog and DDL** | [docs/catalog.md](docs/catalog.md) | Changing the catalog, its cache, DDL or schema changes | The catalog and its cache, which transactions a schema change aborts, online schema changes |
| **Execution** | [docs/execution.md](docs/execution.md) | Changing the planner or an operator | Executor and planner |
| **Testing** | [docs/testing.md](docs/testing.md) | Writing or changing any test, simulation, fuzzer or the regression runner | Property tests and simulation, comparison modes, tiers, ledger, the nine layers |
| **Regression runner** | [testkit/README.md](testkit/README.md) | Setting up a checkout, running or debugging PostgreSQL's tests, running or writing wire scripts, checking a statement against PostgreSQL, or moving to another PostgreSQL version | Setup, commands, results, how a test passes or fails |
| **Rules between packages** | [bloodarch/README.md](bloodarch/README.md) | `testkit/architecture_tests.blood` fails, or you change BloodArch | Its rules, how to write one, and what it cannot see |
| **Parser library** | [pkg/parser-ffi/README.md](pkg/parser-ffi/README.md) | A build fails because `libpg_query` is missing, or its version changes | How to build `libpg_query` |
| **FoundationDB's client library** | [pkg/fdb-ffi/README.md](pkg/fdb-ffi/README.md) | A build or test fails because `libfdb_c` is missing, or its version changes, and before changing the C code around it | How to download `libfdb_c`, and how the C code keeps its callbacks safe |
| **Test audit** | [docs/audit/tier-a-dependencies.md](docs/audit/tier-a-dependencies.md) | Planning which features a milestone needs, working on `test_setup`, or proposing a tier change | Tier split and its reasons, hidden needs of the Tier A tests. [Counts for every test](docs/audit/regression-features.md) are generated |
| **Isolation specs** | [docs/audit/isolation-specs.md](docs/audit/isolation-specs.md) | Testing overlapping transactions, or deciding which of PostgreSQL's isolation tests Tenax must pass | Every spec, sorted by what it says about Tenax |
| **Application audit** | [docs/audit/application-sql.md](docs/audit/application-sql.md) | Working on arrays, locking clauses, JDBC metadata or Milestone 7 | What Gitea and Keycloak really send, and what Phase 1 lacks for them |
| **Workflow** | [docs/workflow.md](docs/workflow.md) | Splitting work, committing, changing CI or dependencies, or upgrading Blood | When a document changes, commits, owner decisions, CI, weekly upgrade |
| **Problems with Blood** | [docs/blood-problems.md](docs/blood-problems.md) | Blood blocks or surprises you, before reporting anything upstream, and after upgrading Blood | Known problems, our workarounds, what was reported and what waits for the owner |
| **Versions** | [docs/VERSIONS.md](docs/VERSIONS.md) | Adding, upgrading or looking up a dependency, image or CI action | Every exact pin and where it is written |
| **Benchmarks** | [docs/BENCHMARKS.md](docs/BENCHMARKS.md) | Running, adding or reporting a benchmark | Rules, workloads, published numbers, performance under faults |
| **After v1.0** | [docs/future/](docs/future/) | Changing an interface these depend on | [Long transactions](docs/future/long-transactions.md), [extensions](docs/future/extensions.md) |

**Accepted decision records are locked.** Only the owner accepts, replaces or rejects one. If one looks wrong or blocks you,
stop and tell the owner why. Write a new record only if the owner agrees.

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
- **Do not add a decision record before you have read
  [When to write one](docs/decisions/README.md#when-to-write-one).** Records are only for major decisions about design, architecture
  or verification, and most changes need none. Everything else goes into the plan or a topic document. Ask the owner before you
  write one.
- **No time estimates** in any document.

## Keep it simple

- Make it work, make it right, make it fast, in that order.
- Choose the simplest design that meets the current milestone. No speculative options, wrappers or abstractions.
- Create a package, file or document only when it has real content.
- Keep one current code path. When you replace something, delete the old one in the same change.
- Handle failures that can really happen. Do not add guards for states that cannot occur.

## No comments in code

- **Do not write comments in code** ([no comments](docs/choices.md#no-comments-in-code)), tests included: no `//`, no `///`, no
  `/* */`. Remove any that you generated. Say it with names, types, small functions and test names. A reason that code
  cannot show goes to `docs/`. `testkit/comments_tests.blood` checks this.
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
- **When Blood blocks you** ([Blood's gaps](docs/choices.md#bloods-gaps)), work around it (a small C shim inside an
  existing FFI package is fine), and add the problem and the workaround to
  [docs/blood-problems.md](docs/blood-problems.md) as it says there. **Report nothing upstream without the owner's permission.** Blood takes no outside pull requests, and we do not maintain a fork. If there is no
  workaround, stop and raise it with the owner.

## Updating the skill

`.agents/skills/blood/` is copied from `skills/blood/` in https://github.com/anomalyco/blood at tag
`v0.0.23` (MIT, see its `LICENSE`, which we add). Don't edit it by hand. When the Blood toolchain version changes, copy the skill again from the matching tag and
update the version here.

## Working in this repository

- Only the main session commits and pushes, after checking the change. Orchestrators and workers never commit.
- Never add a line that credits an AI or a tool to a commit, issue, comment or file.
- Move and rename tracked files with `git mv`.
- Work stops for the owner's approval only at the [gates](docs/plan/README.md#when-the-owner-approves), not after every part.
