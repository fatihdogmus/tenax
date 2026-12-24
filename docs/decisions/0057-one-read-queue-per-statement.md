---
status: accepted
date: 2026-12-24
decision-makers: owner
amends: ADR-0026 (how reads run at the same time)
---

# ADR-0057: All reads of a statement go through one queue with a memory limit

## Context and problem

FoundationDB cannot filter rows, so every row Tenax looks at crosses the network. A query is fast only if many reads are under way at the same
time. The design of the [executor](0026-pull-based-executor.md) wanted to do that with Blood's `scope` and `all`, which start one task per
read. [ADR-0001](0001-fdb-callbacks.md) forbids exactly this, because every waiting task holds a thread and a server stops at about 500 of
them. In our own measurement there, starting 16 reads together also brought 1.8 to 2.6 times the throughput of single reads. How do the
operators of a query start and wait for reads?

## Decision drivers

* One waiting place per statement.
* Memory has a limit that does not depend on how large the rows are.
* `LIMIT 1` does not read a thousand rows.
* The simulator can deliver answers in any order.

## Considered options

* **One read queue per statement, limited in bytes**
* **One task per read** with `scope`/`all`
* **Fixed batches**: start 1,000 reads, wait for all, go on

## Decision

We chose **one read queue per statement, limited in bytes**, because it needs only one waiting task, keeps reads flowing and bounds memory.

Every operator hands its reads to the queue of its statement, marked with where the answer belongs, and takes answers from it. The queue
starts with a few reads and doubles their number whenever the statement had to wait, up to a limit. It never holds more answers than its memory
budget allows, except that the oldest read may always run, so that there is always progress. The interface is part of `KvStore` and
`TxnContext` in Milestone 2, and the executor uses it from Milestone 3 on. The details are in [execution.md](../execution.md#the-read-queue).

### Consequences

* Good, because the executor no longer contradicts the thread rule.
* Good, because one slow read does not hold up the others.
* Good, because index lookups, joins, foreign key checks and scans share one mechanism.
* Bad, because operators become harder to write: they must cope with "not ready yet" and with answers in another order.
* Bad, because the size of an answer is only known when it has arrived. A single read can exceed the budget by one row of up to 100 kB, or by
  a whole piece of a range.

### Confirmation

* A test counts the waiting tasks of a statement that reads 10,000 rows through an index. There is one.
* A property test delivers answers in random order, and the results stay the same.
* A test reads large rows with a small budget and finishes. Another shows that `LIMIT 1` starts only a few reads.

## Pros and cons of the options

### One task per read

* Good, because the code of an operator reads like ordinary code.
* Bad, because a few busy queries use up all threads and stop the server.

### Fixed batches

* Good, because it is simple. YugabyteDB joins with batches of 1,024.
* Bad, because each batch waits for its slowest read, and `LIMIT` reads far too much.

## More information

* The design follows an accepted proposal of CockroachDB (at `v23.2.15`, read for ideas):
  [Index Lookups Memory Limits and Parallelism](https://raw.githubusercontent.com/cockroachdb/cockroach/v23.2.15/docs/RFCS/20210617_index_lookups_memory_limits.md).
  It contains no measurements.
* Gain from reading in parallel: 99th percentile of 639 ms one by one, 451 ms in batches, 331 ms in parallel, in
  [PIQL, VLDB 2012](https://www.vldb.org/pvldb/vol5/p181_michaelarmbrust_vldb2012.pdf), section 8.5, on another key-value store.
* One waiting place for many outside calls: [WSQ/DSQ, SIGMOD 2000](https://sigmodrecord.org/publications/sigmodRecord/0006/pdfs/WSQ%20DSQ_%20A%20Practical%20Approach%20for%20Combined%20Querying%20of%20Databases%20and%20the%20Web.pdf),
  section 4.
* Look again if Blood stops using a thread for each waiting task.
