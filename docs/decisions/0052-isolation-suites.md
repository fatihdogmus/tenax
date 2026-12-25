---
status: accepted
date: 2026-12-24
decision-makers: owner
amends: ADR-0036 (the isolation tests are no longer in Tier C)
amended-by: ADR-0060
---

# ADR-0052: Run PostgreSQL's isolation tests and the Hermitage scenarios in the same runner

## Context and problem

PostgreSQL's regression tests use one session at a time. They say nothing about transactions that overlap, which is where a
distributed database is most likely to be wrong. PostgreSQL has a second suite for this, with 124 *specs*: files that say in
which order the steps of several sessions run. [Hermitage](https://github.com/ept/hermitage) is a small public collection of 14
such stories, one for each known kind of anomaly. How do we use them, although Tenax never waits for a lock and PostgreSQL does?

## Considered options

* **Run both suites now, against PostgreSQL first, and decide later which specs Tenax must pass**
* **Leave the isolation tests out, as part of Tier C**

## Decision

We chose to **run both now**, because the tools and the expected results can be checked against PostgreSQL before an engine
exists.

* PostgreSQL's specs are copied unchanged and frozen, like the regression suite.
* The Hermitage scenarios are adapted to the same form. The changes are listed in
  [their README](../../testkit/hermitage/README.md).
* PostgreSQL's own `isolationtester` runs both.
* On PostgreSQL, every byte must match. The Hermitage scenarios are also judged by serial order
  ([ADR-0050](0050-serial-order.md)).
* Both have scoreboards of their own. They count in no tier and in no gate, until the owner has decided which specs Tenax must
  pass. The proposal is in [isolation-specs.md](../audit/isolation-specs.md).

### Consequences

* Good, because the judge of serial orders is tested on real anomalies: PostgreSQL shows them at its weaker levels.
* Good, because Tenax can be measured with these suites as soon as it runs transactions.
* Bad, because about half of the specs say nothing about Tenax. They test waiting, deadlocks or physical storage.
* Bad, because CI takes longer: about one minute for both suites on the development machine.

### Confirmation

CI runs both suites against PostgreSQL 18.6 on every push and requires that all of them pass.

## Pros and cons of the options

### Leave the isolation tests out, as part of Tier C

This was the plan before.

* Good, because PostgreSQL's text shows who had to wait, which a correct Tenax cannot reproduce.
* Bad, because the stories in many specs are about Tenax too, even if the text is not.

## More information

Hermitage is under the Creative Commons Attribution 4.0 licence, and `NOTICE` names it. The numbers are in
the scoreboards that every CI run attaches.

Related: [ADR-0033](0033-postgresql-test-suite.md) on PostgreSQL's own tests, [ADR-0036](0036-three-tiers.md) on the tiers.
