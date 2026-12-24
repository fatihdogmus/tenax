---
status: accepted
date: 2026-12-24
decision-makers: owner
amends: ADR-0013 (size of the pieces of a row), ADR-0048 (what the format of an index entry is)
---

# ADR-0058: Index entries carry a format byte like rows, and keys and values stay below FoundationDB's limits

## Context and problem

After v1.0, Tenax may keep old versions of rows, so that long reports can read a fixed point in time. Each stored value then needs room for a
mark that says when it was written, and each key may get something added at its end. Rows are prepared for this: their value starts with a
version byte. Index entries have no such rule yet. Keys may be as long as FoundationDB allows, so nothing could be added to them. What must the
first stored format contain so that these features do not need every table rewritten?

## Decision drivers

* Changing a format later means that the code reads two formats, or that all data is converted.
* Preparing must cost almost nothing now.
* Only room is reserved. No feature is built.

## Considered options

* **Reserve room now**: a rule for index entries, sizes below the limits, keys that can be extended
* **Only rows have a version byte**
* **Add nothing, and convert the data when it is needed**

## Decision

We chose to **reserve room now**, because it costs almost nothing, and the format is about to be written for the first time.

The value of an index entry is either empty, which means the oldest format, or starts with the same format byte as a row. Tenax sets its own
limits for keys and for pieces of rows, below those of FoundationDB. The key of one row is never the beginning of another row's key, so
something can always be added at the end. This is part of the codecs in Milestone 2. The numbers are in
[storage.md](../storage.md#key-and-row-encoding).

### Consequences

* Good, because marks of time, locks and old versions can be added without rewriting existing rows and indexes.
* Good, because users get an error with Tenax's own words instead of one from FoundationDB.
* Good, because entries of ordinary indexes stay empty. Only unique indexes and those with `INCLUDE` columns pay one byte per entry.
* Bad, because the longest possible key becomes shorter.
* Neutral, because until the first release the owner can also throw old data away. The gain is then mostly simpler code.

### Confirmation

* A property test generates keys of every type and checks that the key of one row is never the beginning of another's.
* The example bytes of every format ([ADR-0048](0048-stored-format-versions.md)) include index entries, and a value with an unknown format
  byte is refused.
* A test writes a row with the longest key and the largest piece, and adds the reserved suffix. FoundationDB accepts both.

## Pros and cons of the options

### Only rows have a version byte

* Good, because there is nothing more to do.
* Bad, because the value of a unique index is then a bare primary key, which nothing can tell apart from a marked one. A scan of such an index
  at an old point in time could miss rows.

### Convert the data when it is needed

* Good, because nothing is paid for a feature that may never come.
* Bad, because converting a large database online is a project of its own.

## More information

* That old versions also need marks on index entries follows from [Omid, VLDB 2018](http://www.vldb.org/pvldb/vol11/p1795-shacham.pdf), section 6, and
  from our own analysis. Which mark will be needed is not certain.
* Why formats need versions at all: in a study of 123 failed upgrades, 63% came from two versions that did not fit together, and 60% of
  those concerned stored data. [SOSP 2021](https://www.cs.purdue.edu/homes/yonglezh/pub/upgrade-sosp21.pdf), sections 4 and 4.1.
