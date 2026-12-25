# Milestone 10.2: A FoundationDB Client in Blood

[Back to Milestone 10](milestone-10.md)

* **Pure-Blood FDB 8.0 Wire Client (`tenax-fdb-wire`):** implement the FDB 8.0.x wire protocol natively in pure safe Blood over `needs { Net, Clock, Tasks }`, taking high-level architectural inspiration from `libfdb_c` and `fdbgo` while deriving exact binary RPC framing from FDB 8.0.x source. In this order:
  1. The framing of messages, and the connection to a server.
  2. Cluster-file parsing, coordinator discovery, and client-DB-info tracking.
  3. Read versions and reads: GRV proxies, the key-location cache, storage servers, range reads.
  4. Commits: commit proxy routing, conflict-range serialization, versionstamp mutations, and what an unknown commit means without `libfdb_c`'s [internal check](../transactions.md#unknown-commits).
  5. Watches, the metadata version key, and retry loops.
* It is another `KvStore`, so nothing above it changes, and it is chosen when the server starts.
* Keep `tenax-fdb-ffi` (`libfdb_c` 8.0.1+) permanently available via runtime configuration flag and as the differential test oracle. It stays the default until all criteria here pass; then the owner decides ([ADR-0030](../decisions/0030-two-foundationdb-clients.md)).

## Exit criteria

* [ ] **FDB 8.0 RPC framing PBT** (`std.Tape`) passes round-trip and malformed-packet resilience tests for every supported FDB 8.0 wire message.
* [ ] **Stateful differential conformance PBT** (`tenax-fdb-wire` ↔ `tenax-fdb-ffi`) passes across randomized `std.Tape` transaction sequences against a live FDB 8.0.1+ cluster.
* [ ] **`SimNet` TCP-level DST** passes for `tenax-fdb-wire` under packet fragmentation, proxy failover, coordinator elections, and mid-commit TCP resets.
* [ ] The full Milestone 4 real-cluster Jepsen partition suite passes with `tenax-fdb-wire` enabled as the active backend.
