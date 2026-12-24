---
status: accepted
date: 2026-12-24
decision-makers: owner
amended-by: ADR-0053
---

# ADR-0001: Wait for FoundationDB through one `eventfd` per transaction

## Context and problem

Tenax talks to FoundationDB through its C library, `libfdb_c`. A read or a commit returns a *future*: a placeholder that the library fills in
later, on its own network thread. Blood runs many tasks at once, but its runtime does not know that thread. In Blood 0.0.22 every task that
waits also holds an operating system thread, and a process stops at 512 of them on a machine with 32 CPUs. Past that, all other tasks stop
too. How can a Blood task wait for a future without stopping the rest of the server?

## Decision drivers

* Other tasks must keep running while one waits.
* The way of waiting must not break when a client disconnects or a transaction is cancelled.
* The number of waiting tasks must stay well below the thread limit.

## Considered options

* **`eventfd`:** a small C callback writes an `eventfd`, a file descriptor that works as a signal. The task polls it with `std.sys.Poll`
* **`direct`:** the same, but the callback is written in Blood
* **`queue`:** the callback adds to one shared queue, and one extra task wakes the waiting ones
* **`block`:** the task calls the library's blocking function

## Decision

We chose **`eventfd`, one per open transaction**, because it keeps other tasks running, can be cancelled, and needs no extra task.

Two rules come with it:

* **One task starts many reads and then waits for them.** This matters more than the choice of callback.
* **Never one waiting task per client, read or lock.** A few tasks watch all idle client connections, and the number of open transactions has
  a hard limit.

The details are in [foundationdb.md](../foundationdb.md).

### Consequences

* Good, because 480 tasks could wait while other work went on at normal speed.
* Good, because starting 16 reads together brought 1.8 to 2.3 times the throughput of single reads, for about 30% of the CPU per read.
* Bad, because the thread limit stays: a careless wait can stop a whole SQL node.
* Bad, because the server cannot simply give each client a task. It needs its own handling of idle connections.
* Bad, because each open transaction needs file descriptors, up to three of them.
* Bad, because a wait slot may only be used again after its callback has come, even if the transaction was cancelled.

### Confirmation

Milestone 1 ends only when new clients still connect with 5,000 idle connections open. Every Blood upgrade checks whether the thread limit is
gone.

## Pros and cons of the options

### `direct`

* Good, because it costs the same and saves a few lines of C.
* Bad, because a failure in Blood code on the network thread ends the whole process.

### `queue`

* Good, because it was 24 to 39% faster for single reads from 64 waits on.
* Bad, because every program must start and stop the extra task, and waiting tasks cannot be cancelled.

### `block`

* Bad, because 64 waiting tasks stopped all others.
* Bad, because it never had more than 32 reads under way and used 1.5 to 1.8 times the CPU.

## More information

All measurements, what was read in the source, and how to repeat them: [evidence/0001](evidence/0001-fdb-callbacks.md). Its text first appeared
in commit `2c4d284`. It was put into this form in December 2026, and the decision did not change.

`queue` can replace `eventfd` without changing its callers, if the network thread turns out to be the bottleneck. Look at this record again
when Blood no longer holds a thread for each waiting task.

Related: [ADR-0030](0030-two-foundationdb-clients.md) on the FoundationDB client.
