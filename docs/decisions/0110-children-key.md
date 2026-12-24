---
status: accepted
date: 2026-12-24
decision-makers: owner
amends: ADR-0077 (how the search for children conflicts)
---

# ADR-0110: Deleting a parent conflicts on a children key, not on the whole child table

## Context and problem

When a customer is deleted, Tenax must look for orders of that customer. [ADR-0077](0077-foreign-key-reference-key.md) does this with ordinary
reads, which are checked for conflicts. PostgreSQL does not create an index on the column that points to the customer, so there may be none.
Then the search reads the whole table of orders, and any change to any order aborts the deletion of any customer. Such a deletion is also
hard to [renew](0096-renew-the-snapshot.md) when it takes longer than a few seconds. What should the search conflict on?

## Decision drivers

* No child is ever left without its parent.
* Changes that have nothing to do with a customer do not stop its deletion.

## Considered options

* **A children key,** an extra key that stands only for "the set of children of this parent"
* **Ordinary reads,** as before, with advice to create an index
* **Create the index automatically,** as TiDB does

## Decision

We chose **the children key**. It does for the child table what the reference key does for the parent.

* Whoever gives a child row a new foreign key value declares the children key of that parent as written. Nothing is ever stored there.
* Whoever deletes a parent, or changes the columns that children point to, declares its children key as read, and searches the child table
  without a conflict range. Each child that the search finds is declared as read.
* It is the same with and without an index, so there is one protocol to prove.

**This is not proven yet.** It joins the proof of ADR-0077 in Milestone 2. If the proof fails, the search uses ordinary reads again, and the
needless conflicts become a known limit.

The details are in [transactions.md](../transactions.md#foreign-keys) and [storage.md](../storage.md#key-layout).

### Consequences

* Good, because only changes to a customer's own orders can abort its deletion.
* Good, because two new orders of one customer do not disturb each other: both only write the children key.
* Bad, because this is more protocol of our own, and a mistake can leave a child without its parent.
* Bad, because every new child sends one more conflict range to FoundationDB.
* Bad, because the search itself stays slow without an index.

### Confirmation

* Milestone 2: the model shows that no order of steps leaves a child without its parent, and fails when any one of the conflict ranges is removed.
* Milestone 5: in simulation, a parent is deleted while children of other parents change, without an index, and both commit.

## Pros and cons of the options

### Ordinary reads

* Good, because it needs no new protocol. It is the fallback.
* Bad, because users learn of the missing index only from errors in production.

### Create the index automatically

* Good, because the search is fast as well.
* Bad, because every change of the table pays for an index nobody asked for, and it shows up in the catalog, where PostgreSQL has none.

## More information

* Keycloak, installed on PostgreSQL 18.6 on 24 December 2026, has 78 foreign keys, and 5 of them have no index that begins with their columns.
* PostgreSQL's manual on [indexes for foreign keys](https://www.postgresql.org/docs/18/ddl-constraints.html#DDL-CONSTRAINTS-FK).
* TiDB's [design for foreign keys](https://github.com/pingcap/tidb/blob/c7dce8a94f00423ee1a3cad37eed5a0753d8faf7/docs/design/2022-06-22-foreign-key.md).
  The children key is our own idea. No source describes it.
