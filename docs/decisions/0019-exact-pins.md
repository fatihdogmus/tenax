---
status: accepted
date: 2026-12-24
decision-makers: owner
---

# ADR-0019: Pin every dependency to an exact version

## Context and problem

Tenax depends on software from others: a language, a parser, two database servers, container images and the steps of its CI, the checks
that run on every push. All of these get new versions. To *pin* one is to name the exact version that is used. How exactly does Tenax say
which versions it uses?

## Considered options

* **Exact pins everywhere**

No other options were written down.

## Decision

We chose **to pin every dependency, image and CI action to an exact version**. The reason was not written down at the time.

* A pin names a version, and most pins also a *checksum* (a fingerprint of the file) or a commit, so that the content is fixed too.
* One set of versions is used everywhere: the parser, the servers and the tests. The parser must have the grammar of the PostgreSQL server
  that the tests compare with.
* Check that a version exists before pinning it, and change all places of a pin in the same change.
* A change of a dependency needs the owner. The weekly Blood upgrade is the exception ([ADR-0010](0010-weekly-blood-upgrade.md)).

The pins and the places where they are written are in [VERSIONS.md](../VERSIONS.md).

### Consequences

* Good, because CI can cache downloads under keys made of the pins, so a cache never holds anything older than what is pinned.
* Bad, because new versions, with their fixes, arrive only when someone changes the pin.
* Bad, because one pin is written in several places, and all of them have to change together.
* Bad, because not everything is pinned: tools such as the C compiler and Docker come from the machine, and the CI runner, the machine
  image that CI runs on, is named but its content changes.

### Confirmation

CI compares the downloaded archives of Blood and of the parser library with their SHA-256 checksums. CI also fails if a file of PostgreSQL's
regression suite changes.

## More information

Written down after the fact, in December 2026. The decision first appears in commit `f6ac45d`.

Related: [ADR-0065](0065-postgresql-18-6.md) on the PostgreSQL version, [ADR-0018](0018-foundationdb-8.md) on the FoundationDB version, and
[ADR-0010](0010-weekly-blood-upgrade.md) on Blood.
