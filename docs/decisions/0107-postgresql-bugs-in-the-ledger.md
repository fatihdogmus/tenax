---
status: accepted
date: 2026-12-24
decision-makers: owner
amends: ADR-0050 (the categories of the ledger)
---

# ADR-0107: The ledger has a category for bugs of PostgreSQL

## Context and problem

PostgreSQL is the judge of unclear behaviour ([ADR-0047](0047-postgresql-as-oracle.md)), and every accepted difference goes into the ledger with a
category ([ADR-0050](0050-three-tiers.md)). But PostgreSQL has bugs as well, and generated tests find them. None of the categories fits. An agent
that has to make a test pass would then copy the bug. Where does a difference go when PostgreSQL is wrong?

## Considered options

* **A category of its own, `postgres-bug`**
* **Copy the bug,** because clients may rely on it
* **Use the category `out-of-scope`**

## Decision

We chose **a category of its own**, because it keeps "PostgreSQL is wrong" apart from "we do not want this".

An entry needs proof in its reason: a link to PostgreSQL's own bug report or to the release that repairs it, or the sentence of the manual or the SQL
standard that PostgreSQL breaks. As with every entry, the owner approves it. "We think ours is better" is not a reason.

### Consequences

* Good, because agents have a right place for such a case, and nobody has to rebuild a bug.
* Good, because the entries show what to look at when we move to a new version of PostgreSQL.
* Bad, because it is a tempting excuse. Hence the proof and the owner's approval.
* Bad, because a client may rely on the wrong behaviour.

### Confirmation

`testkit` accepts the category and still refuses unknown ones. CI prints the size of the ledger next to the pass rate.

## More information

* Several studies that compare databases found wrong results in PostgreSQL too, for example
  [EET, OSDI 2024](https://www.usenix.org/system/files/osdi24-jiang.pdf).
* Look again if the category collects more than a handful of entries.
