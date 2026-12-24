---
status: accepted
date: 2026-12-25
decision-makers: owner
amends: ADR-0013 (what Phase 1 needs from Tier B)
---

# ADR-0114: Phase 1 stores JSON and gives it back, but does not compute with it

## Context and problem

`json` and `jsonb` were planned for Milestone 11, with everything that belongs to them. But 10 of 13 recorded databases create such a column
at their first start, and then nothing that touches the table works. In Nextcloud, a few such columns block half of all statements it sends. Most
queries only store the value or read it back: 1,314 of 1,485 ([evidence](evidence/0112-applications.md)). What does Phase 1 do?

## Considered options

* **Store and read back,** without operators and functions
* **Everything in Milestone 11,** as planned
* **Everything in Phase 1**

## Decision

We chose **to store and read back**, in Milestone 5:

* Both types as column types, parameters, results and casts from and to text, in text and binary form, with PostgreSQL's errors for invalid input.
* `json` keeps the text as it was written. `jsonb` gives PostgreSQL's form: keys sorted, duplicates removed, numbers as `numeric`.
* Operators, functions, comparison and indexes stay in Milestone 11. Until then they are errors (`0A000`), never wrong answers.

### Consequences

* Good, because it unblocks far more queries than any other missing feature.
* Good, because the stored form can be made ready for Milestone 11 from the start.
* Bad, because Phase 1 grows, and the stored form of `jsonb` has to be chosen before its operators exist. If the choice is bad, it can be
  changed, because [stored formats have versions](0078-stored-format-versions.md).
* Bad, because `SELECT DISTINCT` or `GROUP BY` on a `jsonb` column fails until Milestone 11.

### Confirmation

Milestone 5 ends only when generated JSON texts, valid and invalid, give the same output or error as PostgreSQL 18, in text and binary form.

## Pros and cons of the options

### Everything in Milestone 11

* Bad, because hardly any application outside the two of [ADR-0057](0057-gitea-and-keycloak.md) would start before that.

### Everything in Phase 1

* Bad, because it is a large feature, and only 171 of 15,982 recorded queries need it.
