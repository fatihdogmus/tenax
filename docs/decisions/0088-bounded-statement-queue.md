---
status: accepted
date: 2026-12-24
decision-makers: owner
amends: ADR-0001 (also limits the number of running statements, not only of open transactions)
amended-by: ADR-0101
---

# ADR-0088: Statements wait in one short queue before they touch the database

## Context and problem

When more work arrives than a server can finish, it must refuse some of it, or everything becomes slow. Systems without such a rule can stay
broken after the cause is gone: clients give up and try again, and the retries keep the load high. This is called a metastable failure. Tenax
is exposed to it: slow statements hold their view of the data longer, so more of them conflict, so more are repeated.
[ADR-0001](0001-fdb-callbacks.md) limits the number of open transactions but does not say what happens at the limit. Where does work wait, and
what is refused?

## Decision drivers

* A short disturbance must not leave the server broken.
* A waiting statement costs almost nothing: no thread, no view of the data, no large memory.
* Work that has begun is finished before new work starts.
* The rules are simple enough for the first milestone.

## Considered options

* **One queue per server, limited in length and in waiting time, before the view of the data is taken**
* **Only a limit on connections**
* **No limit, and trust FoundationDB to slow us down**
* **A controller that adjusts itself, with priorities**

## Decision

We chose **one limited queue**, because waiting there costs nothing in FoundationDB and cannot cause a conflict.

* A fixed number of statements runs at a time. Statements of transactions that are already open go first.
* `COMMIT` and `ROLLBACK` never wait in the queue and are never refused.
* What does not fit into the queue, or waits too long, gets an error at once.
* A commit that was already sent is never reported as cancelled, because it may still succeed.
* Health checks look only at the server itself. Trouble with FoundationDB hits all servers at once, and must not remove them all.

The numbers are settings. The queue and the errors are built in Milestone 1, memory limits with the executor in Milestone 3. The rules are in
[foundationdb.md](../foundationdb.md#overload).

### Consequences

* Good, because the server has a known worst case for threads, memory and competing transactions.
* Good, because one place decides who runs, which is where priorities could go later.
* Bad, because clients get an error that PostgreSQL never sends. It has no such queue.
* Bad, because a fixed number is wrong for some workloads. Too low wastes the hardware, too high protects nothing.
* Bad, because each server decides alone. Several servers together can still overload FoundationDB.

### Confirmation

* Milestone 1: with more statements than the server can run, the rate of finished ones stays level and `COMMIT` is never refused.
* Milestone 4: FoundationDB is frozen for a short time under too much load. Afterwards the rate returns to what it was, without help. A commit
  that was cancelled after it was sent never gets `57014`, which means "nothing happened".

## Pros and cons of the options

### Only a limit on connections

* Good, because PostgreSQL has it too, and clients know the error.
* Bad, because it says little about load: 5,000 connections may be idle or all busy.

### Trust FoundationDB to slow us down

* Good, because it protects itself by handing out views of the data more slowly.
* Bad, because statements then pile up inside Tenax, each with memory and perhaps a thread, and a server stops at about 500 threads.

### A controller that adjusts itself

* Good, because it finds a fitting number by itself.
* Bad, because it is much more to build and test. It can be added behind the same queue.

## More information

* [Metastable Failures in the Wild, OSDI 2022](https://www.usenix.org/system/files/osdi22-huang-lexiang.pdf): 22 failures at 11 organisations,
  lasting 1.5 to 73.5 hours. Retries kept more than half of them alive (section 2.2). None of the systems used optimistic transactions.
* [Metastable Failures in Distributed Systems, HotOS 2021](https://sigops.org/s/conferences/hotos/2021/papers/hotos21-s11-bronson.pdf), a short and
  readable introduction.
* [Using load shedding to avoid overload](https://aws.amazon.com/builders-library/using-load-shedding-to-avoid-overload/), Amazon: refuse early and
  cheaply, finish what was started, limit queues in length and time.
* [How to determine a good multi-programming level](https://www.cs.toronto.edu/~bianca/papers/icde_camera.pdf), ICDE 2006: a limited number of running
  transactions with a queue outside. Its numbers are for one old machine with locks and do not fit us.
* Look again when Milestone 7 has measured where throughput peaks.
