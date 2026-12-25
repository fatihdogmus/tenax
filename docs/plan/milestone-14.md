# Milestone 14: Production Security, Operations & v1.0 Certification

[Back to the plan](README.md)

* **Security:** Native TLS termination on `tenax-wire` using Blood's `pkg/tls` behind a replaceable interface ([ADR-0032](../decisions/0032-blood-tls.md)), full PostgreSQL roles & privilege enforcement (`CREATE ROLE`, `GRANT`/`REVOKE`, ownership checks), and Row-Level Security (`CREATE POLICY`, `ENABLE ROW LEVEL SECURITY`).
* **Kubernetes & Operations:** Production Kubernetes manifests/Helm chart (stateless `tenax` Deployment + PDB + HPA paired with FoundationDB Kubernetes Operator), Prometheus metrics, OpenTelemetry tracing, structured audit logging, and graceful SQL-node drain. The chart runs several HAProxy with [the same configuration](../architecture.md#how-clients-reach-a-server) as Docker Compose behind one address ([ADR-0077](../decisions/0077-one-address-through-haproxy.md)), and they can be switched off for users with a load balancer of their own.
* **The client's real address:** HAProxy tells Tenax who the client is, with the PROXY protocol. The log, `pg_stat_activity` and rules by address use it. Tenax accepts this only from load balancers that it was told to trust, because anybody could claim an address otherwise.
* **Old connections move to new servers:** With a setting switched on, a server with clearly more sessions than the others closes idle ones, a few at a time and never inside a transaction, so that pools open them again elsewhere. The servers learn each other's numbers from FoundationDB. Sessions that would lose something, such as a temporary table or an advisory lock, are left alone.
* **Upgrading FoundationDB:** The image of Tenax can carry the clients of two FoundationDB versions, so that Tenax finds the cluster again after an upgrade to a new minor version without being deployed at the same moment. The [interruption](../BENCHMARKS.md#5-performance-under-faults) itself stays, because all FoundationDB processes switch together.
* **Backup & Restore (FDB 8.0):** Point-in-time recovery (PITR) and cluster/database backup/restore CLI built cleanly over FDB 8.0's `fdbbackup`/`fdbrestore` (including range-targeted Bulk Dump/Load) with automated consistency checks. FoundationDB's `range_digest` needs a cluster at rest, so it compares a restored copy with a quiet source. Under load, the data checker and the history of acknowledged commits decide. One database is restored into a separate cluster and copied back ([ADR-0069](../decisions/0069-one-database-can-be-restored.md)). A number per database, raised by every restore, makes all servers drop their sequence blocks and their cached catalog.
* **v1.0 Certification Soak:** Long-running multi-node certification combining Blood DST, `fdbserver` 8.0 Buggify simulation, real-cluster Jepsen partition chaos (on `tenax-fdb-wire`), TPC-C, and full Django/SQLAlchemy/application suites.
* **v1.0 benchmark report:** Repeat every benchmark in [BENCHMARKS.md](../BENCHMARKS.md), including the performance-under-faults run with phases 1–6 in one continuous run, and publish it next to the CockroachDB and YugabyteDB reference numbers.

## To decide with the owner

* **Reading from the nearest copy:** Tenax tells FoundationDB's client in which zone it runs, so that reads prefer a copy there, and HAProxy prefers servers in its own zone. Worth it only for clusters over several zones.

## Exit criteria

* [ ] The tests of Milestone 4 with servers that stop, vanish and are added pass with the Helm chart too, and also when one HAProxy is killed.
* [ ] Behind HAProxy, the log and `pg_stat_activity` show the client's own address. A client that is not a trusted load balancer cannot claim another address.
* [ ] After a server is added, the open connections of pools spread over all servers without an error that an application sees.
* [ ] Tier B privilege and RLS test suites pass; TLS + RBAC security tests pass.
* [ ] A backup taken under active writes restores to a chosen time without losing a commit before it. `range_digest` agrees on a cluster at rest.
* [ ] One database is restored while the others stay in use.
* [ ] The performance-under-faults run passes phases 1–6, the owner's performance targets are met, and the v1.0 benchmark report is published.
* [ ] The previous release and the new one run together on one database under load and faults, through an upgrade and back again. The data checker finds nothing, and no acknowledged commit is lost. If there is no earlier release, the last milestone's build takes its place.
* [ ] v1.0 certification soak completes with zero data-integrity, serializability, or partition-recovery violations, on both Linux x86-64 and arm64, against an FDB 8.0.x release that is not marked as a pre-release.
