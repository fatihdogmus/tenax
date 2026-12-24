# Architecture decision records

The major decisions about Tenax's design, architecture and verification have a record here: what we chose, what else was possible, why, and what
it costs us. Read [when to write one](#when-to-write-one) before you add a record. Records of decisions that no longer hold stay here too. They tell the next reader what was tried, so nobody repeats it or undoes a choice without
knowing its reason.

The format is [MADR](https://adr.github.io/madr/), a widely used form of the architecture decision record (ADR) that
[Michael Nygard](https://cognitect.com/blog/2011/11/15/documenting-architecture-decisions) described in 2011. Start from the
[template](template.md).

* [Decisions that hold](#decisions-that-hold), by topic
* [Decisions that do not hold](#decisions-that-do-not-hold): replaced, dropped or turned down
* [The old numbers D1 to D18](#the-old-numbers-d1-to-d18)

## Records and documents

| | Says | Changes |
|---|---|---|
| **A record** in this folder | One decision and its reason, at the time it was made | Never, once accepted. A new record replaces it |
| **The topic documents** in `docs/` | How Tenax works today, in full detail | With every change of the design |
| **Evidence** in [`evidence/`](evidence/) | Measurements and experiments behind a record | Never |

A topic document links to the records behind it. A record does not repeat the detailed design: it links to it. If a document contradicts an
accepted record, that is a mistake to fix, not a new decision.

## When to write one

**Most changes need no record.** Write one only if all three are true:

1. **It is about design, architecture or verification:**
   * *Design:* how Tenax keeps a guarantee or stores data, such as transactions, conflicts, stored formats, or protocols between servers.
   * *Architecture:* what the system is made of, such as its layers, the borders between packages, or the database and language it builds on.
   * *Verification:* how we know that Tenax is right, such as what judges a result, or what must be proven or simulated.
2. **There was a real choice.** Another option was possible, and somebody could reasonably have taken it.
3. **It is expensive to undo.** Later work builds on it, or a wrong change could damage data or break a guarantee.

A serious idea that was turned down gets a record, as `rejected`, by the same test, and only if somebody is likely to suggest it again.

Everything else has another place, also when the owner decided it:

| What | Where |
|---|---|
| Which features, applications, tests or benchmarks belong to which milestone | [PLAN.md](../PLAN.md) |
| How we work: agents, reviews, commits, CI | [workflow.md](../workflow.md), `AGENTS.md` |
| Licences, and what may be copied | [architecture.md](../architecture.md#licence-and-code-from-others), `NOTICE` |
| Versions of dependencies | [VERSIONS.md](../VERSIONS.md) |
| A detail or a small extension of a design that already has a record | The topic document |
| A choice inside one package that is easy to change | The code |
| What PostgreSQL's behaviour already decides | A test |
| An idea that is not decided yet | [STATUS.md](../STATUS.md#waiting-for-the-owner) |
| A bug, a report or a finding | The conversation, or an issue |

When in doubt, write no record, and change the topic document. An agent that thinks a record is needed first tells the owner in one or two sentences what
the decision is and how it passes the test. It writes the file only if the owner agrees.

Many records up to ADR-0116 were written under a wider rule. They stay, but they are no example of what deserves a record.

## Status

| Status | Meaning |
|---|---|
| `proposed` | Written down, waiting for the owner. Nothing may be built on it |
| `accepted` | Holds now. Everyone follows it |
| `rejected` | Considered and turned down |
| `superseded by ADR-NNNN` | Another record replaced it |
| `deprecated` | No longer holds, and nothing replaced it, for example because its subject is gone |

## Rules

- **Only the owner accepts, rejects or replaces a decision.** Anyone may suggest one.
- **One decision per record.** If two parts could change separately, they are two records.
- **Records are never deleted, and numbers are never reused.** A new record takes the next free number.
- **An accepted record does not change.** To change a decision, write a new record with `supersedes`, and set the old one's status to
  `superseded by ADR-NNNN`. Only the status, links and typing mistakes of an old record may be edited. One exception: where a record says that
  the reason was not written down, the owner may add it later, with the date.
- **If only a part changes,** the new record names that part and lists the old one under `amends`. The old record stays accepted, and gets
  `amended-by`.
- **Be honest.** List what speaks against the choice. Never invent options or reasons: if they were not written down at the time, say so. A
  record written after the fact says so too.
- **Keep it to one or two pages.** Put measurements into `evidence/` and design details into the topic documents.
- **Update the index below in the same change,** and the topic documents that the decision affects.

Name the file `NNNN-short-title.md`, and refer to it as `ADR-NNNN` with a link. The title states the decision, so that the index alone tells
the story: "Row locks conflict instead of waiting", not "Row locking".

## Decisions that hold

ADR-0001 to ADR-0005, and all from ADR-0086 on, were written when the decisions were made. ADR-0006 to ADR-0085 were written later, in the order of the commits in which
the decisions first appear. This is why a record with a low number can replace one with a higher number.

All of these are `accepted`.

### Foundations and scope

| ADR | Decision |
|---|---|
| [0007](0007-apache-license.md) | Release Tenax under the Apache License 2.0 |
| [0008](0008-written-in-blood.md) | Write Tenax in Blood |
| [0009](0009-all-data-in-foundationdb.md) | Keep all data in FoundationDB and none in the SQL nodes |
| [0013](0013-phases-correct-first.md) | Build Tenax in phases, correct first and fast later |
| [0044](0044-platforms.md) | Support Linux on x86-64 and arm64 only |
| [0058](0058-long-transactions-later.md) | Add long transactions and lock waiting after v1.0 |
| [0059](0059-built-in-extensions.md) | Offer popular extensions as built-in versions, after v1.0 |

### Dependencies and licences

| ADR | Decision |
|---|---|
| [0005](0005-code-from-cockroachdb.md) | Use code and tests from CockroachDB v23.2.15, and from no other version |
| [0010](0010-weekly-blood-upgrade.md) | Pin Blood to an exact version and upgrade it every week |
| [0011](0011-work-around-blood.md) | Work around Blood's gaps instead of forking it |
| [0018](0018-foundationdb-8.md) | Use FoundationDB 8.0 although it is marked as a pre-release |
| [0019](0019-exact-pins.md) | Pin every dependency to an exact version |
| [0045](0045-no-copyleft-code.md) | Copy no AGPL, GPL or source-available code |
| [0064](0064-three-ffi-packages.md) | Let only three packages call C code |
| [0065](0065-postgresql-18-6.md) | Follow PostgreSQL 18.6, the version whose grammar our parser has |
| [0116](0116-recordings-are-code.md) | A recording of an application's SQL counts as its code |

### PostgreSQL compatibility

| ADR | Decision |
|---|---|
| [0002](0002-parser-linking.md) | Link `libpg_query` as an archive and convert its JSON tree by hand |
| [0015](0015-postgresql-parser.md) | Parse SQL with PostgreSQL's own parser |
| [0016](0016-postgresql-catalog-data.md) | Take types, functions and operators from PostgreSQL's catalog files |
| [0039](0039-collations.md) | Compare text byte by byte first, and add ICU collations in Phase 3 |
| [0040](0040-exact-errors.md) | Report errors exactly as PostgreSQL does |
| [0047](0047-postgresql-as-oracle.md) | Let a real PostgreSQL server decide unclear behaviour |

### Storage

| ADR | Decision |
|---|---|
| [0020](0020-rows-by-primary-key.md) | Store rows in primary key order, or under a random number if there is no key |
| [0021](0021-hash-buckets.md) | Spread hot keys over hash buckets, in Phase 2 |
| [0022](0022-key-encoding.md) | Encode keys so that their bytes sort like the SQL values |
| [0023](0023-row-encoding.md) | Store rows by column number, so that adding a column rewrites nothing |
| [0024](0024-index-families.md) | Build B-tree indexes first and GIN indexes in Phase 3 |
| [0078](0078-stored-format-versions.md) | Give every stored format a version |
| [0093](0093-room-in-the-stored-format.md) | Index entries carry a format byte like rows, and keys and values stay below FoundationDB's limits |
| [0094](0094-key-layout-from-the-catalog.md) | The catalog describes how a table's keys are built |
| [0102](0102-rows-hold-every-column.md) | A stored row holds every column, also those of its key |
| [0104](0104-one-database-can-be-restored.md) | The key layout allows one database to be restored alone |

### Transactions and sequences

| ADR | Decision |
|---|---|
| [0025](0025-one-foundationdb-transaction.md) | Run each SQL transaction as exactly one FoundationDB transaction |
| [0026](0026-always-strictly-serializable.md) | Run every isolation level as strictly serializable |
| [0027](0027-row-locks-conflict.md) | Row locks conflict instead of waiting |
| [0030](0030-copy-all-or-nothing.md) | `COPY` loads everything or nothing, and is split only on request |
| [0031](0031-write-buffer.md) | Keep a transaction's writes in memory until `COMMIT` |
| [0032](0032-commit-marker-and-fence.md) | Settle an unknown commit with a marker and a fence |
| [0033](0033-sequence-blocks.md) | Hand out sequence numbers from blocks that an epoch can cancel |
| [0074](0074-view-at-first-statement.md) | A transaction's view of the data begins at its first statement |
| [0075](0075-retry-only-whole-transactions.md) | Retry by itself only a single statement of which nothing was sent |
| [0076](0076-skip-locked-opt-in.md) | `SKIP LOCKED` is an error unless a setting turns it into a plain lock |
| [0077](0077-foreign-key-reference-key.md) | Foreign key checks conflict on a reference key, not on the parent row |
| [0096](0096-renew-the-snapshot.md) | A transaction renews its snapshot instead of ending after five seconds |
| [0097](0097-checks-see-the-latest-write.md) | Queries see the writes of earlier commands, checks see the latest write |
| [0108](0108-a-lost-snapshot-stays-lost.md) | A transaction that lost its snapshot can never commit, whatever it rolls back |
| [0110](0110-children-key.md) | Deleting a parent conflicts on a children key, not on the whole child table |
| [0115](0115-advisory-locks-lock.md) | Advisory locks really lock |

### Protocol and sessions

| ADR | Decision |
|---|---|
| [0099](0099-a-cancel-finds-its-server.md) | The cancel key names its server, and other servers pass the request on |
| [0100](0100-nothing-sent-means-no-byte-left.md) | "Nothing was sent" means that no byte has left the server |
| [0101](0101-slow-clients-hold-memory-not-threads.md) | A slow client holds a limited amount of memory, and never a thread |
| [0105](0105-the-session-is-a-plain-function.md) | The session is one plain function, and PostgreSQL judges its model |

### Catalog and schema changes

| ADR | Decision |
|---|---|
| [0034](0034-catalog-in-foundationdb.md) | Keep the catalog in FoundationDB, cached on every node |
| [0035](0035-schema-changes-abort-only-users.md) | A schema change aborts only the transactions that used the changed object |
| [0036](0036-online-schema-changes.md) | Change large tables online, in four states |
| [0089](0089-transaction-keeps-its-catalog.md) | A transaction uses the catalog of its own view of the data until it ends |
| [0090](0090-reload-only-changed-objects.md) | After a schema change, a server reloads only the objects that changed |
| [0091](0091-drop-reads-its-dependents.md) | `DROP` checks its dependents in the database, not in its cache |

### Execution

| ADR | Decision |
|---|---|
| [0037](0037-pull-based-executor.md) | Execute queries with a closed set of pull-based operators |
| [0038](0038-rules-before-costs.md) | Plan by fixed rules first and by cost in Phase 3 |
| [0088](0088-bounded-statement-queue.md) | Statements wait in one short queue before they touch the database |
| [0092](0092-one-read-queue-per-statement.md) | All reads of a statement go through one queue with a memory limit |
| [0111](0111-the-planner-causes-no-errors.md) | The planner never causes an error that the query as written does not have |

### FoundationDB client

| ADR | Decision |
|---|---|
| [0001](0001-fdb-callbacks.md) | Wait for FoundationDB through one `eventfd` per transaction |
| [0041](0041-two-foundationdb-clients.md) | Start with FoundationDB's C client and write one in Blood later |

### Security and deployment

| ADR | Decision |
|---|---|
| [0042](0042-databases-by-key-prefix.md) | Keep many databases in one cluster, separated by a key prefix |
| [0043](0043-blood-tls.md) | Use Blood's own TLS and cryptography, behind a replaceable interface |

### Testing

| ADR | Decision |
|---|---|
| [0003](0003-simulation-speed.md) | Run simulations in the interpreter, as many short seeds |
| [0004](0004-fdbserver-simulator-bridge.md) | Load Tenax into FoundationDB's simulator as a shared library |
| [0046](0046-postgresql-test-suite.md) | Measure compatibility with PostgreSQL's own tests, unchanged |
| [0048](0048-no-special-cases.md) | Never write engine code that recognises a test |
| [0049](0049-two-comparison-modes.md) | Compare test output twice: byte for byte, and with free row order |
| [0050](0050-three-tiers.md) | Sort PostgreSQL's tests into three tiers, and list every accepted difference |
| [0052](0052-generated-input-and-simulation.md) | Test with generated input, simulation and model checking by default |
| [0055](0055-real-clusters-early.md) | Break real clusters before building complex SQL |
| [0068](0068-core-statements.md) | Count single statements as a second gate for Phase 1 |
| [0079](0079-internal-settings.md) | Run the same tests again with other internal settings |
| [0080](0080-borrowed-tests.md) | Borrow tests from other databases, but never their answers |
| [0083](0083-serial-order.md) | Judge overlapping transactions by serial order, not by PostgreSQL's text |
| [0084](0084-replay-commits.md) | Check simulated runs by replaying the commits in FoundationDB's order |
| [0086](0086-isolation-suites.md) | Run PostgreSQL's isolation tests and the Hermitage scenarios in the same runner |
| [0087](0087-no-skipped-tests.md) | CI fails if a test is switched off |
| [0095](0095-judge-tenax-by-commit-order.md) | Tenax must fit the order of its commits, and may not fail a transaction for nothing |
| [0098](0098-the-tape-orders-the-simulation.md) | In simulation, the tape decides in which order things happen |
| [0103](0103-replay-sql-histories-on-postgresql.md) | Runs with real SQL and several sessions are replayed on PostgreSQL |
| [0107](0107-postgresql-bugs-in-the-ledger.md) | The ledger has a category for bugs of PostgreSQL |
| [0109](0109-rocksdb-storage-engine.md) | Test faults and speed on FoundationDB's RocksDB engine |

### Real applications and benchmarks

| ADR | Decision |
|---|---|
| [0057](0057-gitea-and-keycloak.md) | Prove Phase 1 with Gitea and Keycloak, unmodified |
| [0060](0060-published-benchmarks.md) | Run the benchmarks that CockroachDB and YugabyteDB publish |
| [0063](0063-one-development-machine.md) | Run everything that v1.0 needs on one development machine |
| [0069](0069-part-of-arrays.md) | Bring a small part of arrays and `row_number()` into Phase 1 |
| [0071](0071-keycloak-sql-export.md) | Install Keycloak's tables from its own SQL export |
| [0112](0112-more-applications.md) | Test against seven more real applications, three of them in Phase 1 |
| [0113](0113-deferrable-foreign-keys.md) | Foreign keys that are checked at `COMMIT` belong to Phase 1 |
| [0114](0114-stored-json.md) | Phase 1 stores JSON and gives it back, but does not compute with it |

### Ways of working

| ADR | Decision |
|---|---|
| [0056](0056-hosted-ci-only.md) | Keep the repository public and run CI only on GitHub's machines |
| [0066](0066-test-first.md) | Write the failing test before the code |
| [0067](0067-no-comments.md) | Write no comments in code |
| [0073](0073-climbing-rules.md) | Measure progress so that it cannot be faked or slide back |
| [0085](0085-decision-records.md) | Write every major decision down as a record |
| [0106](0106-reviewers-plant-a-bug.md) | Whoever reviews a change plants a bug in it, and a test must notice |

## Decisions that do not hold

| ADR | Decision | Status |
|---|---|---|
| [0006](0006-mit-license.md) | Release Tenax under the MIT License | superseded by [ADR-0007](0007-apache-license.md) |
| [0012](0012-two-ffi-packages.md) | Let only two packages call C code | superseded by [ADR-0064](0064-three-ffi-packages.md) |
| [0014](0014-throwaway-prototype.md) | Build a throwaway prototype first | deprecated |
| [0017](0017-any-postgresql-18.md) | Follow PostgreSQL 18 without naming the minor version | superseded by [ADR-0065](0065-postgresql-18-6.md) |
| [0028](0028-refuse-skip-locked.md) | Always refuse `SKIP LOCKED` | superseded by [ADR-0076](0076-skip-locked-opt-in.md) |
| [0029](0029-retry-if-no-rows-sent.md) | Retry an autocommit statement if no rows were sent | superseded by [ADR-0075](0075-retry-only-whole-transactions.md) |
| [0051](0051-whole-files-only.md) | Finish Phase 1 when whole test files pass | superseded by [ADR-0068](0068-core-statements.md) |
| [0053](0053-workloads-inside-fdbserver.md) | Compile the simulated workloads into FoundationDB's server | superseded by [ADR-0004](0004-fdbserver-simulator-bridge.md) |
| [0054](0054-elle.md) | Check simulated runs with a checker like Elle | superseded by [ADR-0084](0084-replay-commits.md) |
| [0061](0061-rented-machines.md) | Compare with other databases on rented machines | superseded by [ADR-0063](0063-one-development-machine.md) |
| [0062](0062-nothing-from-cockroachdb.md) | Never copy code from CockroachDB | superseded by [ADR-0005](0005-code-from-cockroachdb.md) |
| [0070](0070-all-arrays.md) | Bring all of arrays into Phase 1 | rejected |
| [0072](0072-drop-keycloak.md) | Drop Keycloak from the proof of Phase 1 | rejected |
| [0081](0081-all-cockroachdb-sql-tests.md) | Take over all of CockroachDB's SQL tests | rejected |
| [0082](0082-citus-and-sqlsmith.md) | Copy tests from Citus and code from SQLsmith | rejected |

## The old numbers D1 to D18

Until December 2026 the main decisions were numbered D1 to D18, and one number often held several decisions. Old commits and the files in
[`evidence/`](evidence/) still use these numbers.

| Old number | Subject | Records | Replaced since |
|---|---|---|---|
| D1 | Parser | [ADR-0015](0015-postgresql-parser.md), [ADR-0002](0002-parser-linking.md) | |
| D2 | Catalog data | [ADR-0016](0016-postgresql-catalog-data.md) | |
| D3 | Versions of PostgreSQL and FoundationDB | [ADR-0065](0065-postgresql-18-6.md), [ADR-0018](0018-foundationdb-8.md), [ADR-0019](0019-exact-pins.md) | [ADR-0017](0017-any-postgresql-18.md) |
| D4 | Key layout | [ADR-0020](0020-rows-by-primary-key.md), [ADR-0021](0021-hash-buckets.md) | |
| D5 | Key and row encoding, stored formats | [ADR-0022](0022-key-encoding.md), [ADR-0023](0023-row-encoding.md), [ADR-0078](0078-stored-format-versions.md) | |
| D6 | Transactions, locks, foreign keys, retries, `COPY` | [ADR-0025](0025-one-foundationdb-transaction.md), [ADR-0026](0026-always-strictly-serializable.md), [ADR-0027](0027-row-locks-conflict.md), [ADR-0030](0030-copy-all-or-nothing.md), [ADR-0074](0074-view-at-first-statement.md), [ADR-0075](0075-retry-only-whole-transactions.md), [ADR-0076](0076-skip-locked-opt-in.md), [ADR-0077](0077-foreign-key-reference-key.md) | [ADR-0028](0028-refuse-skip-locked.md), [ADR-0029](0029-retry-if-no-rows-sent.md) |
| D7 | Write buffer, savepoints, unknown commits | [ADR-0031](0031-write-buffer.md), [ADR-0032](0032-commit-marker-and-fence.md) | |
| D8 | Catalog and schema fencing | [ADR-0034](0034-catalog-in-foundationdb.md), [ADR-0035](0035-schema-changes-abort-only-users.md) | |
| D9 | Sequences | [ADR-0033](0033-sequence-blocks.md) | |
| D10 | Executor and planner | [ADR-0037](0037-pull-based-executor.md), [ADR-0038](0038-rules-before-costs.md) | |
| D11 | Collations | [ADR-0039](0039-collations.md) | |
| D12 | Simulation, model checking, generated input | [ADR-0052](0052-generated-input-and-simulation.md), [ADR-0003](0003-simulation-speed.md), [ADR-0004](0004-fdbserver-simulator-bridge.md) | [ADR-0053](0053-workloads-inside-fdbserver.md) |
| D13 | Errors | [ADR-0040](0040-exact-errors.md) | |
| D14 | Comparison modes | [ADR-0049](0049-two-comparison-modes.md) | |
| D15 | Online schema changes | [ADR-0036](0036-online-schema-changes.md) | |
| D16 | Index families | [ADR-0024](0024-index-families.md) | |
| D17 | Databases, security, licence, deployment | [ADR-0042](0042-databases-by-key-prefix.md), [ADR-0043](0043-blood-tls.md), [ADR-0044](0044-platforms.md), [ADR-0007](0007-apache-license.md), [ADR-0045](0045-no-copyleft-code.md) | [ADR-0006](0006-mit-license.md) |
| D18 | FoundationDB client | [ADR-0041](0041-two-foundationdb-clients.md), [ADR-0001](0001-fdb-callbacks.md) | |
