# Milestone 7.2: Temporal, Redmine, Nextcloud & Transaction Lifetimes

[Back to Milestone 7](milestone-7.md)

* Run **Temporal** (core database only), **Redmine** and **Nextcloud**, unmodified, with their own tests, the end-to-end tests included ([seven more applications](../choices.md#seven-more-applications)). Leave out what also fails on PostgreSQL.
  * Temporal expects row locks that wait, and treats `40001` as "outcome unknown", so it may be slow.
  * Redmine sends the widest range of queries, and takes an advisory lock at its first start.
  * Nextcloud needs `tenax.skip_locked`, and a database user that may not create roles.
* **Measure transaction lifetimes** in these applications and in those of [7.1](milestone-7.1.md): how many transactions pass 1, 3 and 5 seconds, and how many fail with `40001`. PostgreSQL connections commonly sit idle inside open transactions, so many may have to [renew their snapshot](../transactions.md#renewing-the-snapshot). Count how many renewals fail, and how many ranges the largest transactions record. The owner uses this data to decide whether [long transactions](../future/long-transactions.md) should move earlier.

## Exit criteria

* [ ] The tests of Temporal, Redmine and Nextcloud, end-to-end tests included, give the same results as on PostgreSQL 18. For Temporal, its load generator finishes and no workflow fails. Each difference is explained, and the owner accepts it.
* [ ] The owner has the transaction-lifetime report.
