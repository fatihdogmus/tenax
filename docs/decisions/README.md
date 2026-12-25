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
   * *Architecture:* what the system is made of, such as its layers, the borders between packages, the database and language it builds on, or the
     PostgreSQL version it follows.
   * *Verification:* how we know that Tenax is right and does not get worse, such as what judges a result, what must be proven or simulated, or what may
     never slide back.
2. **There was a real choice.** Another option was possible, and somebody could reasonably have taken it.
3. **It is expensive to undo.** Later work builds on it, or a wrong change could damage data or break a guarantee.

A serious idea that was turned down gets a record, as `rejected`, by the same test, and only if somebody is likely to suggest it again.

Everything else has another place, also when the owner decided it:

| What | Where |
|---|---|
| Which features, applications, tests or benchmarks belong to which milestone | The [plan](../plan/README.md) |
| How we work: agents, reviews, commits, CI | [workflow.md](../workflow.md), `AGENTS.md` |
| Exact versions of dependencies | [VERSIONS.md](../VERSIONS.md) |
| Licences, and what may be copied | [choices.md](../choices.md#licences-and-code-from-others), `NOTICE` |
| Why the owner chose one of the above, if a later reader will ask | [choices.md](../choices.md), as a short entry |
| A detail or a small extension of a design that already has a record | The topic document |
| A choice inside one package that is easy to change | The code |
| What PostgreSQL's behaviour already decides | A test |
| An idea that is not decided yet | "To decide with the owner" in the file of its [milestone](../plan/README.md#milestones) |
| A bug, a report or a finding | The conversation, or an issue |

When in doubt, write no record, and change the topic document. An agent that thinks a record is needed first tells the owner in one or two sentences what
the decision is and how it passes the test. It writes the file only if the owner agrees.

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

Many records were written after the fact, and say so. This is why a record with a low number can replace one with a higher number.

All of these are `accepted`.

### Foundations and scope

| ADR | Decision |
|---|---|
| [0005](0005-written-in-blood.md) | Write Tenax in Blood |
| [0006](0006-all-data-in-foundationdb.md) | Keep all data in FoundationDB and none in the SQL nodes |
| [0040](0040-long-transactions-later.md) | Add long transactions and lock waiting after v1.0 |
| [0041](0041-built-in-extensions.md) | Offer popular extensions as built-in versions, after v1.0 |

### Dependencies

| ADR | Decision |
|---|---|
| [0009](0009-foundationdb-8.md) | Use FoundationDB 8.0 although it is marked as a pre-release |
| [0075](0075-postgresql-18-6.md) | Follow PostgreSQL 18.6, the version whose grammar our parser has |
| [0042](0042-three-ffi-packages.md) | Let only three packages call C code |

### PostgreSQL compatibility

| ADR | Decision |
|---|---|
| [0002](0002-parser-linking.md) | Link `libpg_query` as an archive and convert its JSON tree by hand |
| [0007](0007-postgresql-parser.md) | Parse SQL with PostgreSQL's own parser |
| [0008](0008-postgresql-catalog-data.md) | Take types, functions and operators from PostgreSQL's catalog files |
| [0028](0028-collations.md) | Compare text byte by byte first, and add ICU collations in Phase 3 |
| [0029](0029-exact-errors.md) | Report errors exactly as PostgreSQL does |
| [0034](0034-postgresql-as-oracle.md) | Let a real PostgreSQL server decide unclear behaviour |

### Storage

| ADR | Decision |
|---|---|
| [0010](0010-rows-by-primary-key.md) | Store rows in primary key order, or under a random number if there is no key |
| [0011](0011-hash-buckets.md) | Spread hot keys over hash buckets, in Phase 2 |
| [0012](0012-key-encoding.md) | Encode keys so that their bytes sort like the SQL values |
| [0013](0013-row-encoding.md) | Store rows by column number, so that adding a column rewrites nothing |
| [0048](0048-stored-format-versions.md) | Give every stored format a version |
| [0058](0058-room-in-the-stored-format.md) | Index entries carry a format byte like rows, and keys and values stay below FoundationDB's limits |
| [0059](0059-key-layout-from-the-catalog.md) | The catalog describes how a table's keys are built |
| [0067](0067-rows-hold-every-column.md) | A stored row holds every column, also those of its key |
| [0069](0069-one-database-can-be-restored.md) | The key layout allows one database to be restored alone |

### Transactions and sequences

| ADR | Decision |
|---|---|
| [0014](0014-one-foundationdb-transaction.md) | Run each SQL transaction as exactly one FoundationDB transaction |
| [0015](0015-always-strictly-serializable.md) | Run every isolation level as strictly serializable |
| [0016](0016-row-locks-conflict.md) | Row locks conflict instead of waiting |
| [0019](0019-copy-all-or-nothing.md) | `COPY` loads everything or nothing, and is split only on request |
| [0020](0020-write-buffer.md) | Keep a transaction's writes in memory until `COMMIT` |
| [0021](0021-commit-marker-and-fence.md) | Settle an unknown commit with a marker and a fence |
| [0022](0022-sequence-blocks.md) | Hand out sequence numbers from blocks that an epoch can cancel |
| [0044](0044-view-at-first-statement.md) | A transaction's view of the data begins at its first statement |
| [0045](0045-retry-only-whole-transactions.md) | Retry by itself only a single statement of which nothing was sent |
| [0046](0046-skip-locked-opt-in.md) | `SKIP LOCKED` is an error unless a setting turns it into a plain lock |
| [0047](0047-foreign-key-reference-key.md) | Foreign key checks conflict on a reference key, not on the parent row |
| [0061](0061-renew-the-snapshot.md) | A transaction renews its snapshot instead of ending after five seconds |
| [0062](0062-checks-see-the-latest-write.md) | Queries see the writes of earlier commands, checks see the latest write |
| [0071](0071-a-lost-snapshot-stays-lost.md) | A transaction that lost its snapshot can never commit, whatever it rolls back |
| [0072](0072-children-key.md) | Deleting a parent conflicts on a children key, not on the whole child table |
| [0074](0074-advisory-locks-lock.md) | Advisory locks really lock |

### Protocol and sessions

| ADR | Decision |
|---|---|
| [0064](0064-a-cancel-finds-its-server.md) | The cancel key names its server, and other servers pass the request on |
| [0065](0065-nothing-sent-means-no-byte-left.md) | "Nothing was sent" means that no byte has left the server |
| [0066](0066-slow-clients-hold-memory-not-threads.md) | A slow client holds a limited amount of memory, and never a thread |
| [0070](0070-the-session-is-a-plain-function.md) | The session is one plain function, and PostgreSQL judges its model |

### Catalog and schema changes

| ADR | Decision |
|---|---|
| [0023](0023-catalog-in-foundationdb.md) | Keep the catalog in FoundationDB, cached on every node |
| [0024](0024-schema-changes-abort-only-users.md) | A schema change aborts only the transactions that used the changed object |
| [0025](0025-online-schema-changes.md) | Change large tables online, in four states |
| [0054](0054-transaction-keeps-its-catalog.md) | A transaction uses the catalog of its own view of the data until it ends |
| [0055](0055-reload-only-changed-objects.md) | After a schema change, a server reloads only the objects that changed |
| [0056](0056-drop-reads-its-dependents.md) | `DROP` checks its dependents in the database, not in its cache |

### Execution

| ADR | Decision |
|---|---|
| [0026](0026-pull-based-executor.md) | Execute queries with a closed set of pull-based operators |
| [0027](0027-rules-before-costs.md) | Plan by fixed rules first and by cost in Phase 3 |
| [0053](0053-bounded-statement-queue.md) | Statements wait in one short queue before they touch the database |
| [0057](0057-one-read-queue-per-statement.md) | All reads of a statement go through one queue with a memory limit |
| [0073](0073-the-planner-causes-no-errors.md) | The planner never causes an error that the query as written does not have |

### FoundationDB client

| ADR | Decision |
|---|---|
| [0001](0001-fdb-callbacks.md) | Wait for FoundationDB through one `eventfd` per transaction |
| [0030](0030-two-foundationdb-clients.md) | Start with FoundationDB's C client and write one in Blood later |

### Security and deployment

| ADR | Decision |
|---|---|
| [0031](0031-databases-by-key-prefix.md) | Keep many databases in one cluster, separated by a key prefix |
| [0032](0032-blood-tls.md) | Use Blood's own TLS and cryptography, behind a replaceable interface |
| [0077](0077-one-address-through-haproxy.md) | Clients reach Tenax at one address, through an HAProxy that we ship |
| [0078](0078-deployed-and-scaled-separately.md) | Tenax and FoundationDB are deployed, scaled and upgraded separately |

### Testing

| ADR | Decision |
|---|---|
| [0003](0003-simulation-speed.md) | Run simulations in the interpreter, as many short seeds |
| [0004](0004-fdbserver-simulator-bridge.md) | Load Tenax into FoundationDB's simulator as a shared library |
| [0033](0033-postgresql-test-suite.md) | Measure compatibility with PostgreSQL's own tests, unchanged |
| [0035](0035-two-comparison-modes.md) | Compare test output twice: byte for byte, and with free row order |
| [0036](0036-three-tiers.md) | Sort PostgreSQL's tests into three tiers, and list every accepted difference |
| [0037](0037-generated-input-and-simulation.md) | Test with generated input, simulation and model checking by default |
| [0043](0043-core-statements.md) | Count single statements as a second gate for Phase 1 |
| [0049](0049-internal-settings.md) | Run the same tests again with other internal settings |
| [0050](0050-serial-order.md) | Judge overlapping transactions by serial order, not by PostgreSQL's text |
| [0051](0051-replay-commits.md) | Check simulated runs by replaying the commits in FoundationDB's order |
| [0052](0052-isolation-suites.md) | Run PostgreSQL's isolation tests and the Hermitage scenarios in the same runner |
| [0060](0060-judge-tenax-by-commit-order.md) | Tenax must fit the order of its commits, and may not fail a transaction for nothing |
| [0063](0063-the-tape-orders-the-simulation.md) | In simulation, the tape decides in which order things happen |
| [0068](0068-replay-sql-histories-on-postgresql.md) | Runs with real SQL and several sessions are replayed on PostgreSQL |
| [0076](0076-climbing-rules.md) | Measure progress so that it cannot be faked or slide back |

## Decisions that do not hold

| ADR | Decision | Status |
|---|---|---|
| [0017](0017-refuse-skip-locked.md) | Always refuse `SKIP LOCKED` | superseded by [ADR-0046](0046-skip-locked-opt-in.md) |
| [0018](0018-retry-if-no-rows-sent.md) | Retry an autocommit statement if no rows were sent | superseded by [ADR-0045](0045-retry-only-whole-transactions.md) |
| [0038](0038-workloads-inside-fdbserver.md) | Compile the simulated workloads into FoundationDB's server | superseded by [ADR-0004](0004-fdbserver-simulator-bridge.md) |
| [0039](0039-elle.md) | Check simulated runs with a checker like Elle | superseded by [ADR-0051](0051-replay-commits.md) |

## The old numbers D1 to D18

Until December 2026 the main decisions were numbered D1 to D18, and one number often held several decisions. Old commits and the files in
[`evidence/`](evidence/) still use these numbers.

| Old number | Subject | Records | Replaced since |
|---|---|---|---|
| D1 | Parser | [ADR-0007](0007-postgresql-parser.md), [ADR-0002](0002-parser-linking.md) | |
| D2 | Catalog data | [ADR-0008](0008-postgresql-catalog-data.md) | |
| D3 | Versions of PostgreSQL and FoundationDB | [ADR-0075](0075-postgresql-18-6.md), [ADR-0009](0009-foundationdb-8.md), [exact pins](../choices.md#exact-pins) | [any PostgreSQL 18](../choices.md#any-postgresql-18) |
| D4 | Key layout | [ADR-0010](0010-rows-by-primary-key.md), [ADR-0011](0011-hash-buckets.md) | |
| D5 | Key and row encoding, stored formats | [ADR-0012](0012-key-encoding.md), [ADR-0013](0013-row-encoding.md), [ADR-0048](0048-stored-format-versions.md) | |
| D6 | Transactions, locks, foreign keys, retries, `COPY` | [ADR-0014](0014-one-foundationdb-transaction.md), [ADR-0015](0015-always-strictly-serializable.md), [ADR-0016](0016-row-locks-conflict.md), [ADR-0019](0019-copy-all-or-nothing.md), [ADR-0044](0044-view-at-first-statement.md), [ADR-0045](0045-retry-only-whole-transactions.md), [ADR-0046](0046-skip-locked-opt-in.md), [ADR-0047](0047-foreign-key-reference-key.md) | [ADR-0017](0017-refuse-skip-locked.md), [ADR-0018](0018-retry-if-no-rows-sent.md) |
| D7 | Write buffer, savepoints, unknown commits | [ADR-0020](0020-write-buffer.md), [ADR-0021](0021-commit-marker-and-fence.md) | |
| D8 | Catalog and schema fencing | [ADR-0023](0023-catalog-in-foundationdb.md), [ADR-0024](0024-schema-changes-abort-only-users.md) | |
| D9 | Sequences | [ADR-0022](0022-sequence-blocks.md) | |
| D10 | Executor and planner | [ADR-0026](0026-pull-based-executor.md), [ADR-0027](0027-rules-before-costs.md) | |
| D11 | Collations | [ADR-0028](0028-collations.md) | |
| D12 | Simulation, model checking, generated input | [ADR-0037](0037-generated-input-and-simulation.md), [ADR-0003](0003-simulation-speed.md), [ADR-0004](0004-fdbserver-simulator-bridge.md) | [ADR-0038](0038-workloads-inside-fdbserver.md) |
| D13 | Errors | [ADR-0029](0029-exact-errors.md) | |
| D14 | Comparison modes | [ADR-0035](0035-two-comparison-modes.md) | |
| D15 | Online schema changes | [ADR-0025](0025-online-schema-changes.md) | |
| D16 | Index families | [B-tree indexes first](../choices.md#b-tree-indexes-first) | |
| D17 | Databases, security, licence, deployment | [ADR-0031](0031-databases-by-key-prefix.md), [ADR-0032](0032-blood-tls.md), [Linux only](../choices.md#linux-only), [Apache License 2.0](../choices.md#apache-license-20), [no AGPL or GPL code](../choices.md#no-agpl-gpl-or-source-available-code) | [the MIT License](../choices.md#apache-license-20) |
| D18 | FoundationDB client | [ADR-0030](0030-two-foundationdb-clients.md), [ADR-0001](0001-fdb-callbacks.md) | |
