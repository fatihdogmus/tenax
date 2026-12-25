# Milestone 7.4: Deployment

[Back to Milestone 7](milestone-7.md)

How somebody else installs Tenax, on one machine or in Kubernetes. The design comes first, and the owner sees it before anything is built.

* **The design** answers:
  * Where FoundationDB comes from: a cluster that exists already, given by its cluster file, or one that FoundationDB's own Kubernetes operator runs. The two stay [separate](../decisions/0078-deployed-and-scaled-separately.md).
  * Which settings the chart offers, with which defaults, and where passwords come from.
  * Who may reach FoundationDB. Anybody who can has all the data, so only Tenax may.
  * How long Kubernetes waits for a server that leaves, so that it fits the [shutdown](../server.md#shutdown).
  * How machines are chosen, so that losing one never takes all servers or all HAProxy.
* **The image to publish** is [distroless](../choices.md#a-distroless-image), for x86-64 and arm64, and CI builds it. Docker Compose and the tests use the same image from then on. A job builds it again regularly, so that security fixes and new time zone rules reach users without a new version of Tenax.
* **Helm chart:** Tenax servers and several HAProxy with [the same configuration](../architecture.md#how-clients-reach-a-server) as Docker Compose, behind one address ([ADR-0077](../decisions/0077-one-address-through-haproxy.md)). HAProxy can be switched off for users with a load balancer of their own.
* **Docker Compose for trying it out:** one command starts everything on one machine.
* **Guides:** a first start in a few minutes, and an installation in Kubernetes. Both say what is [not ready yet](milestone-7.md#the-first-pre-release).

Metrics, tracing, adding servers automatically and the guide for operators stay in [Milestone 14.2](milestone-14.2.md).

## To decide with the owner

* The design, before it is built.
* The new tools: Helm, a small Kubernetes for the tests on the development machine, and FoundationDB's operator.

## Exit criteria

* [ ] On an empty Kubernetes, the guide leads to a working `psql` without any step that it does not name. The same holds for Docker Compose on an empty machine.
* [ ] The tests of [Milestone 4.1](milestone-4.1.md) with servers that stop, vanish and are added pass with the chart too, and also when one HAProxy is killed.
* [ ] The published image starts, serves clients and stops cleanly as an ordinary user, with a read-only file system and without any special rights.
* [ ] The chart is upgraded to another build of Tenax under load. No new connection fails, and no data is moved.
* [ ] The chart works with a FoundationDB cluster that exists already and with one from the operator. A program outside Tenax cannot reach the one from the operator.
* [ ] CI checks the chart on every push that changes it.
