# Milestone 14.3: Backup, Restore & Upgrades

[Back to Milestone 14](milestone-14.md)

* **Backup & Restore (FDB 8.0):** Point-in-time recovery (PITR) and cluster/database backup/restore CLI built cleanly over FDB 8.0's `fdbbackup`/`fdbrestore` (including range-targeted Bulk Dump/Load) with automated consistency checks. FoundationDB's `range_digest` needs a cluster at rest, so it compares a restored copy with a quiet source. Under load, the data checker and the history of acknowledged commits decide.
* **One database alone** is restored into a separate cluster and copied back ([ADR-0069](../decisions/0069-one-database-can-be-restored.md)). A number per database, raised by every restore, makes all servers drop their sequence blocks and their cached catalog.
* **Upgrading Tenax:** old and new servers share one database while they are replaced in turn, and the [format version](../storage.md#changing-a-stored-format) is raised only when all are new. Until then it is possible to go back.
* **Upgrading FoundationDB:** The image of Tenax can carry the clients of two FoundationDB versions, so that Tenax finds the cluster again after an upgrade to a new minor version without being deployed at the same moment. The [interruption](../benchmarks/README.md#5-performance-under-faults) itself stays, because all FoundationDB processes switch together.

## Exit criteria

* [ ] A backup taken under active writes restores to a chosen time without losing a commit before it. `range_digest` agrees on a cluster at rest.
* [ ] One database is restored while the others stay in use.
* [ ] The previous release and the new one run together on one database under load and faults, through an upgrade and back again. The data checker finds nothing, and no acknowledged commit is lost. If there is no earlier release, the last milestone's build takes its place.
* [ ] FoundationDB is upgraded under load to another version, and Tenax goes on by itself afterwards. The interruption is measured and published. If there is no newer minor version yet, a patch release takes its place.
