---
status: accepted
date: 2026-12-24
decision-makers: owner
---

# ADR-0028: Compare text byte by byte first, and add ICU collations in Phase 3

## Context and problem

A *collation* is the rule for sorting text. PostgreSQL offers many. The simplest ones, `C` and `POSIX`, compare text byte by byte.
Others follow the rules of a language, for example through *ICU*, a library for language-aware sorting. Tenax also stores text inside
keys, which FoundationDB sorts by their bytes. Which collations does Tenax support, and when?

## Considered options

* **`C` and `POSIX` in Phase 1, ICU collations in Phase 3**

No other options were written down.

## Decision

We chose **byte order only in Phase 1, and ICU collations in Phase 3**. The reason for starting with byte order was not written down at the
time. ICU collations belong to the part of PostgreSQL that Phase 3 adds.

In Phase 3, text in an indexed column is planned to be stored as an ICU *sort key*, a string of bytes that sorts in the order of the
language, inside the key encoding of [ADR-0012](0012-key-encoding.md). Sorting and comparison operators will use ICU's comparison.

The details are in [postgres-compatibility.md](../postgres-compatibility.md#collations).

### Consequences

* Good, because in Phase 1 the order of text is the order of its bytes, which is the order FoundationDB keeps.
* Bad, because until Phase 3, text cannot be sorted by the rules of a language. For example, byte order puts `Z` before `a`.
* Bad, because in Phase 3 the key encoding has to handle sort keys as well as plain bytes.

### Confirmation

Milestone 11 ends only when PostgreSQL's tests for ICU collations pass, apart from row order where a query does not ask for one, and
generated tests of sort order match PostgreSQL 18 on Unicode text.

## More information

Written down after the fact, in December 2026. The decision first appears in commit `f6ac45d`.

Related: [ADR-0012](0012-key-encoding.md) on key encoding.
