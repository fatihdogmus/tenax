---
status: accepted
date: 2026-12-24
decision-makers: owner
amended-by: ADR-0072
---

# ADR-0047: Foreign key checks conflict on a reference key, not on the parent row

## Context and problem

A *foreign key* says that a child row, such as an order, points to a parent row that exists, such as a customer. Tenax must stop one
transaction from removing the parent while another adds a child. It does this with *conflict ranges*: keys that a transaction
declares as read or as written, so that FoundationDB fails a commit that clashes. A parent row is stored under one key. If the check
reads it in the ordinary way, every new order fails when someone changes the customer's phone number. What should the check conflict
on?

## Considered options

* **A reference key,** an extra key that stands only for "this parent key exists"
* **Ordinary reads of the parent,** with the needless conflicts accepted

## Decision

We chose **the reference key**, because changes to the parent's other columns then abort nobody.

* A check that finds the parent reads it without a conflict range, and declares the reference key as read. Nothing is ever stored
  there.
* Deleting a referenced parent, or changing the columns that children point to, declares the reference key as written.
* A check that finds no parent, and the search for children when a parent is deleted, use ordinary reads, which are checked for
  conflicts.

**This is not proven yet.** `pkg/verify`, Blood's model checker, must prove it in Milestone 2, before Milestone 5 uses it. If the
proof fails, checks use ordinary reads, and the needless conflicts become a known limit.

The details are in [transactions.md](../transactions.md#foreign-keys) and [storage.md](../storage.md#key-layout).

### Consequences

* Good, because changing a customer's phone number does not abort new orders of that customer.
* Bad, because this is a protocol of our own: the parent row's key alone no longer protects a child, and a mistake can leave a child
  without its parent.
* Bad, because every change that deletes a parent or changes its referenced columns must declare the reference key.
* Bad, because the design may have to be given up if the proof fails.

### Confirmation

Milestone 2 ends only when `pkg/verify` shows that no order of steps leaves a child without its parent, that a change to a parent's
other columns aborts nobody, and that removing either conflict range makes the check fail. Milestone 5 ends only when simulated
clusters under faults never leave a child without its parent, and adding a child never fails because other columns of its parent
changed.

## Pros and cons of the options

### Ordinary reads of the parent

* Good, because it needs no protocol of our own. It is the fallback.
* Bad, because adding a child fails whenever another column of the parent changes at the same time.

## More information

Written down after the fact, in December 2026. The decision first appears in commit `f4b4a8b`. A study had first suggested
accepting the needless conflicts.

Look at this record again if the proof in Milestone 2 fails. Related: [ADR-0016](0016-row-locks-conflict.md) on row locks.
