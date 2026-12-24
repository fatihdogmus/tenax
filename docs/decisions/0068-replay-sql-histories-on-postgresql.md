---
status: accepted
date: 2026-12-24
decision-makers: owner
amends: ADR-0051 (what committed transactions are replayed on)
---

# ADR-0068: Runs with real SQL and several sessions are replayed on PostgreSQL

## Context and problem

After a simulated run, Tenax replays the committed transactions one by one, in FoundationDB's order, on a small reference database in memory
([ADR-0051](0051-replay-commits.md)). That finds mistakes between sessions. But the reference database understands simple reads and writes, not
SQL with joins, constraints, cascades and `ON CONFLICT`. Teaching it all that would mean writing a second SQL engine, with mistakes of its own.
Who judges a run in which several sessions send real SQL at the same time?

## Decision drivers

* The judge must understand all the SQL that Tenax does.
* Mistakes that also happen with a single session must be found too.
* No second SQL engine.

## Considered options

* **PostgreSQL,** one transaction after another in the order of the commits
* **Tenax itself,** one transaction after another
* **A reference database that grows** with the features

## Decision

We chose **PostgreSQL**, because it already is our judge for single statements ([ADR-0034](0034-postgresql-as-oracle.md)), and once the order of the
commits is known, nothing has to wait and nothing has to be guessed.

Random sessions send generated SQL to several Tenax nodes on a real FoundationDB. The test notes every statement, its result and its
error, and the stamp of each commit. Then PostgreSQL runs the committed transactions one after another in that order, including savepoints and
statements that failed. Results, error codes and the final tables must agree.

The reference database stays for the simulation, because the simulation cannot call PostgreSQL. This check begins in Milestone 3 and grows with the
features. The details are in [testing.md](../testing.md#the-history-checker).

### Consequences

* Good, because constraints, cascades, indexes and savepoints are judged while sessions overlap.
* Good, because the same rule already judges the isolation tests ([ADR-0060](0060-judge-tenax-by-commit-order.md)). This adds generated ones.
* Bad, because these runs are not deterministic. A failure is a recorded history, and the same seed may not repeat it.
* Bad, because some differences are intended: which transaction fails with `40001`, the numbers of sequences, and the order of rows without `ORDER BY`.
* Bad, because PostgreSQL can be wrong as well. Such cases go to the ledger ([PostgreSQL's bugs](../choices.md#postgresqls-bugs)).

### Confirmation

* The check finds each of these when it is built in on purpose: an index entry that is not written, a cascade that misses a row added at the same
  time, and a scan that does not record what it read.
* With one session, it finds what the comparison of single statements finds.

## Pros and cons of the options

### Tenax itself

* Good, because it needs no translation and no exceptions, and it runs in the simulation too.
* Bad, because it repeats its own mistakes. In a study of 35 serious transaction bugs, replaying whole transactions on the same database would have
  shown 42.9%, and replaying single statements 91.4%.

### A reference database that grows

* Good, because it works in the simulation, where a failure can be repeated and shrunk.
* Bad, because it becomes a second engine. The more it knows, the more its own mistakes look like mistakes of Tenax.

## More information

* The two numbers: [WriteCheck, VLDB 2025](https://www.vldb.org/pvldb/vol18/p2547-cui.pdf), section 3.2. It replays on the database under test and
  compares the final state. The step to PostgreSQL is ours.
* Small cases are enough to find most bugs: [Understanding Transaction Bugs, ICSE 2024](https://wsdou.github.io/papers/2024-icse-txbug.pdf), section 4.
* Checkers that only see single keys miss rows that *should have been* found by a condition:
  [Emme, EuroSys 2024](https://www.doc.ic.ac.uk/~afd/papers/2024/EuroSys.pdf), sections 1 and 7.1.
* FoundationDB gives the stamp of a commit to the client that made it:
  [C API](https://apple.github.io/foundationdb/api-c.html), `fdb_transaction_get_versionstamp`.
* Look again if turning simulated statements back into SQL text turns out to be easy. Then the histories of the simulation can be judged this way too.
