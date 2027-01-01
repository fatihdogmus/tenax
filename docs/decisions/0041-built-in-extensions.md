---
status: accepted
date: 2026-12-24
decision-makers: owner
---

# ADR-0041: Offer popular extensions as built-in versions, after v1.0

## Context and problem

An *extension* adds types and functions to PostgreSQL, normally as compiled C code that the server loads. Applications switch one on with
`CREATE EXTENSION`. How should Tenax offer what these extensions do?

## Considered options

* **Built-in versions,** written in Blood, the language of Tenax
* **Load C extension modules,** as PostgreSQL does

## Decision

We chose **built-in versions of 20 popular extensions, after v1.0**. Loading C extension modules is not planned. The reason for this was not
written down at the time.

* `CREATE EXTENSION` switches on the built-in version, with the same SQL names, types, operators and errors as the real extension.
* Until a version exists, `CREATE EXTENSION` for one of these names fails with `0A000`, PostgreSQL's error code for a feature that is not
  supported, and says that the extension is planned.
* Nothing as large as Citus, PostGIS or TimescaleDB is included.
* The list was chosen from published figures on what people install and use. `ltree` is on it because the owner asked for it. Some small
  ones are judgement picks.

The list, its groups and its order are in [future/extensions.md](../future/extensions.md).

### Consequences

* Good, because an application can use the same SQL for these extensions as on PostgreSQL.
* Bad, because every extension has to be written again by us. The code of a GPL or source-available one may not be copied
  ([no AGPL or GPL code](../choices.md#no-agpl-gpl-or-source-available-code)).
* Bad, because an extension that is not on the list does not work, and v1.0 has none of them.
* Bad, because the built-in `pgcrypto`, which does encryption, rests on Blood's cryptography, which is unaudited: no outside review has
  checked it.

### Confirmation

Each built-in version is checked against the real extension in a PostgreSQL container, the *oracle* whose answers count as correct.

## More information

Written down after the fact, in December 2026. The decision first appears in commit `f6ac45d`.

`btree_gin` comes before v1.0: [why](../choices.md#btree_gin-before-the-other-extensions).

Related: [ADR-0005](0005-written-in-blood.md) on Blood, and [ADR-0040](0040-long-transactions-later.md). `pgmq`, a message queue on the
list, needs `SKIP LOCKED`, so it needs the work of that record or its own way to hand out messages.
