# Milestone 4.1: One Address for Clients

[Back to Milestone 4](milestone-4.md)

* **An image of Tenax** with FoundationDB's client library and never its server ([ADR-0078](../decisions/0078-deployed-and-scaled-separately.md)).
* **HAProxy in Docker Compose** with [our configuration](../architecture.md#how-clients-reach-a-server) in front of three servers ([ADR-0077](../decisions/0077-one-address-through-haproxy.md)). Its version is pinned in [VERSIONS.md](../VERSIONS.md). A new server is found by its name in DNS.
* **The health check** tells "leaving" (404) from "gone".
* **Leaving gently:** a server that is told to stop goes on accepting clients for a short time that can be set, and only then begins its [shutdown](../server.md#shutdown).
* **PgBouncer** in transaction mode, beside the application, as an optional layer that must work.

## Exit criteria

* [ ] Statements are cancelled through the load balancer, and each one ends early, whichever server the request reaches.
* [ ] Killing a SQL node drops only its own sockets; other SQL nodes continue uninterrupted.
* [ ] While clients connect all the time through HAProxy, each Tenax server is stopped and started again in turn. No new connection fails, and no statement that is running is cut before the shutdown timeout.
* [ ] A Tenax server's machine vanishes without closing its connections. Its clients get an error soon and not after minutes, and can connect again. A server that is only slow for a moment keeps its sessions.
* [ ] A Tenax server that is added under load gets its share of new connections, without a change of the configuration and without being flooded.
* [ ] The same load runs through PgBouncer in transaction mode, beside the application, also with prepared statements and cancelled statements.
