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
- **Update the lists in the same change,** and the topic documents that the decision affects. A record that is accepted goes into the list in
  [AGENTS.md](../../AGENTS.md#decision-records), and one that no longer holds moves from there to the [table below](#decisions-that-do-not-hold).

Name the file `NNNN-short-title.md`, and refer to it as `ADR-NNNN` with a link. The title states the decision, so that the list alone tells
the story: "Row locks conflict instead of waiting", not "Row locking".

## Decisions that hold

**The list is in [AGENTS.md](../../AGENTS.md#decision-records),** by topic, because every agent goes through it at the start of a task. All records
in it are `accepted`.

Many records were written after the fact, and say so. This is why a record with a low number can replace one with a higher number.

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
