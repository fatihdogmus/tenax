# Milestone 14.2: Kubernetes & Operations

[Back to Milestone 14](milestone-14.md)

* **Helm chart:** Production Kubernetes manifests (stateless `tenax` Deployment + PDB + HPA paired with FoundationDB Kubernetes Operator), and graceful SQL-node drain. The chart runs several HAProxy with [the same configuration](../architecture.md#how-clients-reach-a-server) as Docker Compose behind one address ([ADR-0077](../decisions/0077-one-address-through-haproxy.md)), and they can be switched off for users with a load balancer of their own.
* **Watching it run:** Prometheus metrics, OpenTelemetry tracing, and structured audit logging. As in the [log](../server.md#log), none of them ever holds the text of a statement, a parameter or a password.
* **Old connections move to new servers:** With a setting switched on, a server with clearly more sessions than the others closes idle ones, a few at a time and never inside a transaction, so that pools open them again elsewhere. The servers learn each other's numbers from FoundationDB. Sessions that would lose something, such as a temporary table or an advisory lock, are left alone.
* **A guide for operators:** sizes, settings, what each metric means, and what to do when something fails.

## To decide with the owner

* **Reading from the nearest copy:** Tenax tells FoundationDB's client in which zone it runs, so that reads prefer a copy there, and HAProxy prefers servers in its own zone. Worth it only for clusters over several zones.

## Exit criteria

* [ ] The tests of Milestone 4.1 with servers that stop, vanish and are added pass with the Helm chart too, and also when one HAProxy is killed.
* [ ] After a server is added, the open connections of pools spread over all servers without an error that an application sees.
* [ ] For each kind of fault of Milestone 4.2, the metrics show what is wrong while it happens. The test that [searches the log for a secret](../server.md#log) covers metrics, traces and the audit log too.
