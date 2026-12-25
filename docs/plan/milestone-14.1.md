# Milestone 14.1: TLS & the Client's Address

[Back to Milestone 14](milestone-14.md)

* **TLS:** Native TLS termination on `tenax-wire` using Blood's `pkg/tls` behind a replaceable interface ([ADR-0032](../decisions/0032-blood-tls.md)). A setting can refuse connections without it. Certificates can be replaced without a restart. That neither library is audited is said in the README, the documentation and the log.
* **SCRAM with channel binding** (`SCRAM-SHA-256-PLUS`), so that nobody in the middle can pass a login on.
* **The client's real address:** HAProxy tells Tenax who the client is, with the PROXY protocol. The log, `pg_stat_activity` and rules by address use it. Tenax accepts this only from load balancers that it was told to trust, because anybody could claim an address otherwise.
* **Rules by address:** who may connect to which database from where, and how they must prove it.
* **The TLS handshake costs far more than a password check,** so it must not run in the [watching task](../server.md#tasks), and unfinished ones count towards the [limits before login](../foundationdb.md#before-login).

## Exit criteria

* [ ] TLS + RBAC security tests pass. All five drivers connect with TLS, and a client that checks the certificate refuses a wrong one.
* [ ] Generated broken, hostile and unfinished handshakes never crash the server, and do not disturb clients that are logged in.
* [ ] Behind HAProxy, the log and `pg_stat_activity` show the client's own address. A client that is not a trusted load balancer cannot claim another address.
