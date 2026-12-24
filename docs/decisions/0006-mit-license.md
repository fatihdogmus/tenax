---
status: superseded by ADR-0007
date: 2026-12-24
decision-makers: owner
---

# ADR-0006: Release Tenax under the MIT License

## Context and problem

The repository of Tenax began with one file: a licence. A licence says what other people may do with the code. Under which licence should
Tenax be released?

## Considered options

* **The MIT License**

No other options were written down.

## Decision

We chose **the MIT License**. The reason was not written down at the time.

### Consequences

* Good, because everyone may use, change, copy and sell the software, if they keep the copyright notice and the licence text.
* Good, because the licence text is short.
* Bad, because the text has no explicit *patent grant*: a sentence that gives users the right to use patents of the authors that the code
  needs.

## More information

Written down after the fact, in December 2026. The decision first appears in commit `84ba38c`.

It was replaced by [ADR-0007](0007-apache-license.md). The owner moved to the Apache License 2.0, because it contains an explicit patent
grant and is the licence that FoundationDB uses.
