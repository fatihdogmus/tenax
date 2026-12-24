---
status: accepted
date: 2026-12-24
decision-makers: owner
supersedes: ADR-0006
---

# ADR-0007: Release Tenax under the Apache License 2.0

## Context and problem

Tenax was first released under the MIT License ([ADR-0006](0006-mit-license.md)). A licence says what other people may do with the code.
Tenax stands on FoundationDB, and may take code and data from PostgreSQL. Under which licence should Tenax be released?

## Considered options

* **The Apache License 2.0**
* **Stay with the MIT License** ([ADR-0006](0006-mit-license.md))

## Decision

We chose **the Apache License 2.0**, because it contains an explicit patent grant and is the licence that FoundationDB uses. A *patent
grant* is a sentence in a licence that gives users the right to use patents of the authors that the code needs.

Third-party material is listed in the file `NOTICE` at the top of the repository. This includes what comes from PostgreSQL, which stays
under the PostgreSQL License.

The details are in [architecture.md](../architecture.md#databases-security-and-deployment). What code Tenax may take from others is a
separate decision: [ADR-0045](0045-no-copyleft-code.md).

### Consequences

* Good, because users get an explicit right to the patents that the code needs.
* Good, because Tenax and FoundationDB have the same licence.
* Bad, because `NOTICE` has to be kept up to date. A change that brings in third-party material must add it there.

## Pros and cons of the options

### Stay with the MIT License

* Good, because its text is shorter.
* Bad, because it has no explicit patent grant.

## More information

Written down after the fact, in December 2026. The decision first appears in commit `f6ac45d`.

Related: [ADR-0006](0006-mit-license.md), which this record replaces, and [ADR-0045](0045-no-copyleft-code.md) on licences that Tenax does
not copy from.
