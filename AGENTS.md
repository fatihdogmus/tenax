# Tenax agent instructions

Tenax is a stateless, PostgreSQL-compatible SQL engine on FoundationDB, written in Blood.

> **Test first, always.** Before you add or change behaviour or fix a bug, load the `tdd` skill and follow it: write the
> test, **see it fail for the right reason**, and only then write the code. If your harness has no skill tool, read
> `.agents/skills/tdd/SKILL.md`. This holds for every agent, subagents included. Only pure refactors, renames, documents
> and configuration are exempt.

> **Read lazily.** Do not read every document up front. Open one when your task touches its topic. **If you change
> something a document covers, you must read that document first.** The [decision records](#decision-records) are the
> exception: go through their list at the start of every task, and read the ones that it touches.

> **Most changes touch no document.** A document changes only when a decision, a rule or something users see changes.
> **Never write down** results, test numbers, dates, commits, progress, or what the code already says: they belong in the
> conversation, in CI and in Git. If the next ordinary change to the code would make a sentence wrong, leave it out. What we
> decided goes to the plan or a topic document, and only a major design decision to `docs/decisions/`, with its
> measurements in `docs/decisions/evidence/`. The one exception is `docs/benchmarks/`, which keeps the result of every run. This file holds only what every task needs.
> [More](docs/workflow.md#when-a-document-changes)

## Documents

| Topic | Document | Read when | Contents |
|---|---|---|---|
| **Rules for decisions** | [docs/decisions/README.md](docs/decisions/README.md) | Meeting an old D number or a record that is not in the [list below](#decision-records), and **always before adding a decision record** | What deserves a record, the rules for writing one, and the replaced and rejected records |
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
| **Benchmarks** | [docs/benchmarks/README.md](docs/benchmarks/README.md) | Running, adding or reporting a benchmark, and before making something faster | How to run them, rules, planned workloads, published numbers. One folder per benchmark: how it is run, PostgreSQL's reference, the trend, and every run with what to improve next |
| **After v1.0** | [docs/future/](docs/future/) | Changing an interface these depend on | [Long transactions](docs/future/long-transactions.md), [extensions](docs/future/extensions.md) |

## Decision records

> **Go through this list at the start of every task,** and again when the task turns to something new. **Read every record that
> your task touches, in full, before you design, write or review anything.** The titles say what was decided. The records say
> why, what was turned down and what must not break. Whoever briefs a subagent names the records that it must read.

**Accepted decision records are locked.** Only the owner accepts, replaces or rejects one. If one looks wrong or blocks you,
stop and tell the owner why. Write a new record only if the owner agrees. All records below hold. The
[replaced and rejected ones](docs/decisions/README.md#decisions-that-do-not-hold) are listed with the rules for writing one.

**Foundations and scope**

- [0005](docs/decisions/0005-written-in-blood.md) Write Tenax in Blood
- [0006](docs/decisions/0006-all-data-in-foundationdb.md) Keep all data in FoundationDB and none in the SQL nodes
- [0040](docs/decisions/0040-long-transactions-later.md) Add long transactions and lock waiting after v1.0
- [0041](docs/decisions/0041-built-in-extensions.md) Offer popular extensions as built-in versions, after v1.0

**Dependencies**

- [0009](docs/decisions/0009-foundationdb-8.md) Use FoundationDB 8.0 although it is marked as a pre-release
- [0075](docs/decisions/0075-postgresql-18-6.md) Follow PostgreSQL 18.6, the version whose grammar our parser has
- [0042](docs/decisions/0042-three-ffi-packages.md) Let only three packages call C code

**PostgreSQL compatibility**

- [0002](docs/decisions/0002-parser-linking.md) Link `libpg_query` as an archive and convert its JSON tree by hand
- [0007](docs/decisions/0007-postgresql-parser.md) Parse SQL with PostgreSQL's own parser
- [0008](docs/decisions/0008-postgresql-catalog-data.md) Take types, functions and operators from PostgreSQL's catalog files
- [0028](docs/decisions/0028-collations.md) Compare text byte by byte first, and add ICU collations in Phase 3
- [0029](docs/decisions/0029-exact-errors.md) Report errors exactly as PostgreSQL does
- [0034](docs/decisions/0034-postgresql-as-oracle.md) Let a real PostgreSQL server decide unclear behaviour

**Storage**

- [0010](docs/decisions/0010-rows-by-primary-key.md) Store rows in primary key order, or under a random number if there is no key
- [0011](docs/decisions/0011-hash-buckets.md) Spread hot keys over hash buckets, in Phase 2
- [0012](docs/decisions/0012-key-encoding.md) Encode keys so that their bytes sort like the SQL values
- [0013](docs/decisions/0013-row-encoding.md) Store rows by column number, so that adding a column rewrites nothing
- [0048](docs/decisions/0048-stored-format-versions.md) Give every stored format a version
- [0058](docs/decisions/0058-room-in-the-stored-format.md) Index entries carry a format byte like rows, and keys and values stay below FoundationDB's limits
- [0059](docs/decisions/0059-key-layout-from-the-catalog.md) The catalog describes how a table's keys are built
- [0067](docs/decisions/0067-rows-hold-every-column.md) A stored row holds every column, also those of its key
- [0069](docs/decisions/0069-one-database-can-be-restored.md) The key layout allows one database to be restored alone

**Transactions and sequences**

- [0014](docs/decisions/0014-one-foundationdb-transaction.md) Run each SQL transaction as exactly one FoundationDB transaction
- [0015](docs/decisions/0015-always-strictly-serializable.md) Run every isolation level as strictly serializable
- [0016](docs/decisions/0016-row-locks-conflict.md) Row locks conflict instead of waiting
- [0019](docs/decisions/0019-copy-all-or-nothing.md) `COPY` loads everything or nothing, and is split only on request
- [0020](docs/decisions/0020-write-buffer.md) Keep a transaction's writes in memory until `COMMIT`
- [0021](docs/decisions/0021-commit-marker-and-fence.md) Settle an unknown commit with a marker and a fence
- [0022](docs/decisions/0022-sequence-blocks.md) Hand out sequence numbers from blocks that an epoch can cancel
- [0044](docs/decisions/0044-view-at-first-statement.md) A transaction's view of the data begins at its first statement
- [0045](docs/decisions/0045-retry-only-whole-transactions.md) Retry by itself only a single statement of which nothing was sent
- [0046](docs/decisions/0046-skip-locked-opt-in.md) `SKIP LOCKED` is an error unless a setting turns it into a plain lock
- [0047](docs/decisions/0047-foreign-key-reference-key.md) Foreign key checks conflict on a reference key, not on the parent row
- [0061](docs/decisions/0061-renew-the-snapshot.md) A transaction renews its snapshot instead of ending after five seconds
- [0062](docs/decisions/0062-checks-see-the-latest-write.md) Queries see the writes of earlier commands, checks see the latest write
- [0071](docs/decisions/0071-a-lost-snapshot-stays-lost.md) A transaction that lost its snapshot can never commit, whatever it rolls back
- [0072](docs/decisions/0072-children-key.md) Deleting a parent conflicts on a children key, not on the whole child table
- [0074](docs/decisions/0074-advisory-locks-lock.md) Advisory locks really lock
- [0079](docs/decisions/0079-advisory-locks-with-a-fence.md) An advisory lock is a record in FoundationDB, and losing it stops its owner from committing

**Protocol and sessions**

- [0064](docs/decisions/0064-a-cancel-finds-its-server.md) The cancel key names its server, and other servers pass the request on
- [0065](docs/decisions/0065-nothing-sent-means-no-byte-left.md) "Nothing was sent" means that no byte has left the server
- [0066](docs/decisions/0066-slow-clients-hold-memory-not-threads.md) A slow client holds a limited amount of memory, and never a thread
- [0070](docs/decisions/0070-the-session-is-a-plain-function.md) The session is one plain function, and PostgreSQL judges its model

**Catalog and schema changes**

- [0023](docs/decisions/0023-catalog-in-foundationdb.md) Keep the catalog in FoundationDB, cached on every node
- [0024](docs/decisions/0024-schema-changes-abort-only-users.md) A schema change aborts only the transactions that used the changed object
- [0025](docs/decisions/0025-online-schema-changes.md) Change large tables online, in four states
- [0054](docs/decisions/0054-transaction-keeps-its-catalog.md) A transaction uses the catalog of its own view of the data until it ends
- [0055](docs/decisions/0055-reload-only-changed-objects.md) After a schema change, a server reloads only the objects that changed
- [0056](docs/decisions/0056-drop-reads-its-dependents.md) `DROP` checks its dependents in the database, not in its cache

**Execution**

- [0026](docs/decisions/0026-pull-based-executor.md) Execute queries with a closed set of pull-based operators
- [0027](docs/decisions/0027-rules-before-costs.md) Plan by fixed rules first and by cost in Phase 3
- [0053](docs/decisions/0053-bounded-statement-queue.md) Statements wait in one short queue before they touch the database
- [0057](docs/decisions/0057-one-read-queue-per-statement.md) All reads of a statement go through one queue with a memory limit
- [0073](docs/decisions/0073-the-planner-causes-no-errors.md) The planner never causes an error that the query as written does not have
- [0080](docs/decisions/0080-no-row-order-without-order-by.md) Without `ORDER BY` a query promises no row order, so the planner may choose any

**FoundationDB client**

- [0001](docs/decisions/0001-fdb-callbacks.md) Wait for FoundationDB through one `eventfd` per transaction
- [0030](docs/decisions/0030-two-foundationdb-clients.md) Start with FoundationDB's C client and write one in Blood later

**Security and deployment**

- [0031](docs/decisions/0031-databases-by-key-prefix.md) Keep many databases in one cluster, separated by a key prefix
- [0032](docs/decisions/0032-blood-tls.md) Use Blood's own TLS and cryptography, behind a replaceable interface
- [0077](docs/decisions/0077-one-address-through-haproxy.md) Clients reach Tenax at one address, through an HAProxy that we ship
- [0078](docs/decisions/0078-deployed-and-scaled-separately.md) Tenax and FoundationDB are deployed, scaled and upgraded separately

**Testing**

- [0003](docs/decisions/0003-simulation-speed.md) Run simulations in the interpreter, as many short seeds
- [0004](docs/decisions/0004-fdbserver-simulator-bridge.md) Load Tenax into FoundationDB's simulator as a shared library
- [0033](docs/decisions/0033-postgresql-test-suite.md) Measure compatibility with PostgreSQL's own tests, unchanged
- [0035](docs/decisions/0035-two-comparison-modes.md) Compare test output twice: byte for byte, and with free row order
- [0036](docs/decisions/0036-three-tiers.md) Sort PostgreSQL's tests into three tiers, and list every accepted difference
- [0037](docs/decisions/0037-generated-input-and-simulation.md) Test with generated input, simulation and model checking by default
- [0043](docs/decisions/0043-core-statements.md) Count single statements as a second gate for Phase 1
- [0049](docs/decisions/0049-internal-settings.md) Run the same tests again with other internal settings
- [0050](docs/decisions/0050-serial-order.md) Judge overlapping transactions by serial order, not by PostgreSQL's text
- [0051](docs/decisions/0051-replay-commits.md) Check simulated runs by replaying the commits in FoundationDB's order
- [0052](docs/decisions/0052-isolation-suites.md) Run PostgreSQL's isolation tests and the Hermitage scenarios in the same runner
- [0060](docs/decisions/0060-judge-tenax-by-commit-order.md) Tenax must fit the order of its commits, and may not fail a transaction for nothing
- [0063](docs/decisions/0063-the-tape-orders-the-simulation.md) In simulation, the tape decides in which order things happen
- [0068](docs/decisions/0068-replay-sql-histories-on-postgresql.md) Runs with real SQL and several sessions are replayed on PostgreSQL
- [0076](docs/decisions/0076-climbing-rules.md) Measure progress so that it cannot be faked or slide back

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

## No old data exists

- **Tenax has no deployments and no existing data. Never handle, suggest or ask about backward compatibility.** No migrations,
  no marks for old databases, no second code path, no raised format version, and no question to the owner about what happens to
  databases made before a change.
- Change stored formats, keys, catalog rows, settings and interfaces in place, together with their example bytes and documents.
  Whoever has a test database creates it again.
- This holds until the owner says that Tenax is released.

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
- After editing, run the test files that belong to the change with `blood test FILE...`. Before you finish, run `blood check` and `blood lint`, which must find nothing, not even advice.
- **When Blood blocks you** ([Blood's gaps](docs/choices.md#bloods-gaps)), work around it (a small C shim inside an
  existing FFI package is fine), and add the problem and the workaround to
  [docs/blood-problems.md](docs/blood-problems.md) as it says there. **Report nothing upstream without the owner's permission.** Blood takes no outside pull requests, and we do not maintain a fork. If there is no
  workaround, stop and raise it with the owner.

## Updating the skill

`.agents/skills/blood/` is copied from `skills/blood/` in https://github.com/anomalyco/blood at tag
`v0.0.30` (MIT, see its `LICENSE`, which we add). Don't edit it by hand. When the Blood toolchain version changes, copy the skill again from the matching tag and
update the version here.

## Tasks and handover between sessions

This applies only where `session-master-kit/` exists. It is [Session Master Kit](https://github.com/lsliwko/session-master-kit),
installed locally and ignored by Git, like its data in `.smk/`. A checkout or worktree without it works as before.

- **One session is the master.** Only it writes the numbered tasks and questions and `.smk/handover.md`. Load the skill
  `handover-session-master` to continue earlier work, take over, hand off, or record a task or question.
- **Never claim the master role on your own.** `python3 -I session-master-kit/master.py who` names the master, and `claim`
  replaces it without asking. Claim if there is none and you need to write, or if the user asks for it.
- **`BLOCKED (master lock)` and `BLOCKED (file lock)` are stops.** Another session owns the file. Report it.
- **Orchestrators and workers never claim.** Their own rules are in the `subagent` skill.
- This is the place for progress and open work. Decisions still go to the plan or a topic document, and nothing in `docs/`
  may refer to a task or question number.
- This file wins over the kit's manual. Do not use the kit's own agents, copies, merges or commit commands here.

## Working in this repository

- Each orchestrator pushes its work to a branch `feature/NAME` and opens a pull request, where CI runs all tests. Only the main session merges into
  `main`, after checking the change. Workers never commit. [How](docs/workflow.md#checking-a-change)
- Run only the tests that your change touches, by name. Never run whole suites on the development machine.
- Never add a line that credits an AI or a tool to a commit, issue, comment or file.
- Move and rename tracked files with `git mv`.
- Work stops for the owner's approval only at the [gates](docs/plan/README.md#when-the-owner-approves), not after every part.
