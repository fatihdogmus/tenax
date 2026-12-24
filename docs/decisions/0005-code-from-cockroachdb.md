---
status: accepted
date: 2026-12-24
decision-makers: owner
supersedes: ADR-0062
---

# ADR-0005: Use code and tests from CockroachDB v23.2.15, and from no other version

## Context and problem

CockroachDB is a distributed SQL database that also speaks PostgreSQL's protocol, and its tests cover cases that PostgreSQL's own tests do not.
It was published under the Business Source License 1.1. That licence is *source-available*: everyone may read the code, but not use it freely.
Tenax takes no such code ([ADR-0045](0045-no-copyleft-code.md)). The licence turns into the Apache License 2.0 on a fixed date, separately for
each version:

| Version | State |
|---|---|
| `v23.2.15` | Apache License 2.0 since 2026-10-01 (`licenses/BSL.txt` in that version) |
| `v23.2.16` and later 23.2 releases | A newer, restrictive licence |
| `v24.1.0` | Business Source License until 2027-04-01 |
| `pkg/ccl` and other files under the CockroachDB Community License, in every version | Never become open source |

This is a reading of the licence texts, not legal advice. May we use anything from CockroachDB, and what?

## Considered options

* **Use `v23.2.15` only**
* **Use nothing from CockroachDB** ([ADR-0062](0062-nothing-from-cockroachdb.md)), the rule until then
* **Take over all of its SQL tests** ([ADR-0081](0081-all-cockroachdb-sql-tests.md))

## Decision

We chose **`v23.2.15` only** (commit `3497fb02dce0beb6fc2bbf76c1ed7ad69cc31344`), because this version is open source now.

* Never use files under the CockroachDB Community License. No other version may be opened as a source, not even for a small fix.
* Follow the Apache License: keep the original header, mark the changes, and list the files in `NOTICE`.
* Some files come from others and may not be copied: `logic_test/with` from line 428 comes from a blog without a licence, and
  `pkg/workload/tpch` holds code from the TPC's generator. The parts of the SQL tests that come from PostgreSQL's suite are not needed, because
  Tenax has the originals.
* **Its recorded answers are never used.** Every expected result is recorded from PostgreSQL 18 ([ADR-0080](0080-borrowed-tests.md)).

A ported file starts like this, above its original header:

```text
Ported to Blood from CockroachDB v23.2.15, <path>. Modified by the Tenax authors.
The Business Source License below changed to the Apache License 2.0 on 2026-10-01.
```

What is taken:

| What | Why | When |
|---|---|---|
| The 43 wire scripts in `pkg/sql/pgwire/testdata/pgtest` | They test the protocol message by message, as drivers use it. `psql` cannot | Milestone 1 |
| Eight files of `pkg/sql/logictest/testdata/logic_test`: `partial_index`, `upsert`, `lookup_join`, `select_index`, `union`, `order_by`, `check_constraints`, `decimal` | Odd values as index keys. CockroachDB also turns values into sorted bytes, so it breaks in the same places | Milestone 5 |

### Consequences

* Good, because we get tests for the protocol and for index keys that PostgreSQL's suite does not have.
* Bad, because the answers have to be recorded again. At least one wire script expects an error text that PostgreSQL does not send, and
  CockroachDB's test runner ignores most error texts.
* Bad, because fixes in later versions are out of reach. When a later version changes its licence, using it needs a new decision by the owner.
* The rule against source-available code stays. This version is no longer that.

### Confirmation

Every ported file names its source in its header and in `NOTICE`. The owner approves each file before it is taken.

## Pros and cons of the options

### Use nothing from CockroachDB

* Good, because no licence has to be checked.
* Bad, because its reason is gone for this version, and the tests would be lost.

## More information

First written in commit `f4b4a8b`. It was put into this form in December 2026, and the decision did not change.
