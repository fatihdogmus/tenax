# Architecture decision records

Every major decision about Tenax has a record here: what we chose, what else was possible, why, and what it costs us. Records of
decisions that no longer hold stay here too. They tell the next reader what was tried, so nobody repeats it or undoes a choice without
knowing its reason.

The format is [MADR](https://adr.github.io/madr/), a widely used form of the architecture decision record (ADR) that
[Michael Nygard](https://cognitect.com/blog/2011/11/15/documenting-architecture-decisions) described in 2011. Start from the
[template](template.md).

## Records and documents

| | Says | Changes |
|---|---|---|
| **A record** in this folder | One decision and its reason, at the time it was made | Never, once accepted. A new record replaces it |
| **The topic documents** in `docs/` | How Tenax works today, in full detail | With every change of the design |
| **Evidence** in `evidence/` | Measurements and experiments behind a record | Never |

A topic document links to the records behind it. A record does not repeat the detailed design: it links to it. If a document contradicts an
accepted record, that is a mistake to fix, not a new decision.

## When to write one

Write a record when a choice is hard to reverse, affects several packages, sets a rule for later work, changes what users see, adds a
dependency or a licence, or replaces an earlier decision. Also write one, as `rejected`, for a serious idea that was turned down.

Do not write one for a bug fix, a choice inside one package that is easy to change, or something PostgreSQL's behaviour already decides.

## Status

| Status | Meaning |
|---|---|
| `proposed` | Written down, waiting for the owner. Nothing may be built on it |
| `accepted` | Holds now. Everyone follows it |
| `rejected` | Considered and turned down |
| `superseded by ADR-NNNN` | Another record replaced it |
| `deprecated` | No longer holds, and nothing replaced it, for example because its subject is gone |

## Rules

- **Only the owner accepts, rejects or replaces a decision.** Anyone may propose one.
- **One decision per record.** If two parts could change separately, they are two records.
- **Records are never deleted, and numbers are never reused.** A new record takes the next free number.
- **An accepted record does not change.** To change a decision, write a new record with `supersedes`, and set the old one's status to
  `superseded by ADR-NNNN`. Only the status, links and typing mistakes of an old record may be edited.
- **If only a part changes,** the new record names that part and lists the old one under `amends`. The old record stays accepted, and gets
  `amended-by`.
- **Be honest.** List what speaks against the choice. Never invent options or reasons: if they were not written down at the time, say so. A
  record written after the fact says so too.
- **Keep it to one or two pages.** Put measurements into `evidence/` and design details into the topic documents.
- **Update the index below in the same change,** and the topic documents that the decision affects.

Name the file `NNNN-short-title.md`, and refer to it as `ADR-NNNN` with a link. The title states the decision, so that the index alone tells
the story: "Row locks conflict instead of waiting", not "Row locking".

## Index

| ADR | Decision | Status |
|---|---|---|
| [0001](0001-fdb-callbacks.md) | Waiting for FoundationDB futures from Blood tasks | accepted |
| [0002](0002-parser-linking.md) | Linking `libpg_query` and converting its parse tree | accepted |
| [0003](0003-simulation-speed.md) | Simulation speed in the Blood interpreter | accepted |
| [0004](0004-fdbserver-simulator-bridge.md) | Running Tenax inside FoundationDB's simulator | accepted |
| [0005](0005-code-from-cockroachdb.md) | Using code and tests from CockroachDB v23.2.15 | accepted |
