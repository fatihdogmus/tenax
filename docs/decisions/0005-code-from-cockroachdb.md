# ADR 0005: Using code and tests from CockroachDB v23.2.15

Status: accepted by the owner

## Context

Tenax takes no source-available code. CockroachDB was published under the Business Source License 1.1, which is
source-available. That licence turns into the Apache License 2.0 on a fixed date, separately for each version.

| Version | State |
|---|---|
| `v23.2.15` | Apache License 2.0 since 2026-10-01 (`licenses/BSL.txt` in that version) |
| `v23.2.16` and later 23.2 releases | A newer, restrictive licence |
| `v24.1.0` | Business Source License until 2027-04-01 |
| `pkg/ccl` and other files under the CockroachDB Community License, in every version | Never become open source |

This is a reading of the licence texts, not legal advice.

## Decision

- Code and tests may be used from **`v23.2.15` only** (commit `3497fb02dce0beb6fc2bbf76c1ed7ad69cc31344`), and never from files under
  the CockroachDB Community License. No other version may be opened as a source, not even for a small fix.
- Use follows the Apache License: keep the original header, mark the changes, and list the files in `NOTICE`.
- Some of its files come from others. The parts of its SQL tests that come from PostgreSQL's suite are not needed, because Tenax has the
  originals. `logic_test/with` from line 428 comes from a blog without a licence, and `pkg/workload/tpch` holds code from the TPC's
  generator. Neither may be copied.
- **Its recorded answers are never used.** Every expected result is recorded from PostgreSQL 18. At least one of its wire
  scripts expects an error text that PostgreSQL does not send, and its test runner ignores most error texts.

A ported file starts like this, above its original header:

```text
Ported to Blood from CockroachDB v23.2.15, <path>. Modified by the Tenax authors.
The Business Source License below changed to the Apache License 2.0 on 2026-10-01.
```

## What is taken

| What | Why | When |
|---|---|---|
| The 43 wire scripts in `pkg/sql/pgwire/testdata/pgtest` | They test the protocol message by message, as drivers use it. `psql` cannot | Milestone 1 |
| Eight files of `pkg/sql/logictest/testdata/logic_test`: `partial_index`, `upsert`, `lookup_join`, `select_index`, `union`, `order_by`, `check_constraints`, `decimal` | Odd values as index keys. CockroachDB also turns values into sorted bytes, so it breaks in the same places | Milestone 5 |

The other SQL tests (31,420 statements in all) are not taken. Reading a sample suggests that about half would agree with PostgreSQL after
a conversion, and most of those repeat PostgreSQL's own suite.

## Consequences

- `AGENTS.md` still forbids source-available code. This version is no longer that.
- When a later version changes its licence, using it needs a new decision by the owner.
