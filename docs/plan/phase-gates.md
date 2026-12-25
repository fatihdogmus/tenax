# What each phase must prove

A phase is done when all of this holds. The milestones contain the detailed criteria.

## Phase 0: Prototype (Milestone P)

`psql` creates a table, inserts and selects a row through Blood, `libpg_query` and a real FDB 8.0.1 cluster, and the four risk questions have written answers. Done: [ADR-0001](../decisions/0001-fdb-callbacks.md), [ADR-0002](../decisions/0002-parser-linking.md), [ADR-0003](../decisions/0003-simulation-speed.md), [ADR-0004](../decisions/0004-fdbserver-simulator-bridge.md).

## Phase 1: MVP (Milestones 0–7)

Core OLTP SQL on a distributed core that survives network splits.

1. **Automatic failover & partition tolerance:** Multi-node Blood DST (`Tasks.Deterministic` + `SimClock` + `SimNet` + `SimKvStore` + `std.Tape` fault shrinking) passes strict-serializability history checks across asymmetric partitions, blackholes, clock skew, and `commit_unknown_result`; `pkg/verify` proves session and marker-vs-GC state machines; real-cluster Jepsen-style fault suite survives coordinator/storage/log/SQL-node kills and network splits with zero lost acknowledged commits and zero duplicate writes.
2. **Zero manual shard keys:** Unmodified schemas load without distribution clauses and spread across ≥3 FDB storage servers.
3. **Online rebalancing:** Adding/excluding FDB storage processes under active load moves data automatically with nothing worse than retryable errors.
4. **Tier A Postgres compatibility:** 100% of Tier A passes serially and in parallel (order-aware mode) with frozen expected files and an empty or owner-approved ledger, and the owner's share of the [core statements](../testing.md#the-core-statements) passes; full-suite scoreboard tracked on every commit.
5. **Ubiquitous PBT:** Codec order/round-trip, algebraic hash/equality coherence, wire text-vs-binary, stateful `SimKvStore` ↔ FDB 8.0 conformance, metamorphic planner equivalence, and shrunk differential SQL fuzzing all pass in CI.
6. **Deployment:** somebody else can install Tenax by the guides, with Docker Compose and with the Helm chart.

## Phase 2: Scale (Milestones 8–10)

Online DDL, write scaling, a FoundationDB client in Blood, and simulation inside `fdbserver`.

1. F1 online schema state machine (`pkg/verify` + multi-node DST) backfills indexes/constraints on live multi-GB tables under concurrent writes and partitions with zero corruption.
2. Hot-range detector + hash-salted indexes sustain horizontal write scaling on sequential-PK workloads.
3. Pure-Blood FDB 8.0 wire client (`tenax-fdb-wire`) passes RPC framing PBT, stateful differential conformance PBT against `tenax-fdb-ffi` (`libfdb_c` 8.0.1), `SimNet` TCP-level DST, and the full Milestone 4 real-cluster Jepsen partition suite.
4. Full-stack `fdbserver` 8.0 C++20 simulator bridge executes Tenax workloads directly under FDB's Buggify fault injector with zero invariant violations.

## Phase 3: v1.0 (Milestones 11–14)

Near-100% logical PostgreSQL compatibility, and ready for production.

1. **Tier A + Tier B pass gate:** 100% of logical PostgreSQL regression tests pass (order-aware mode), covering `PL/pgSQL`, triggers, window functions, arrays, `JSONB`, GIN indexes, ICU collations, declarative partitioning, views, and RBAC/RLS.
2. Cost-based planner + statistics active, verified by metamorphic planner PBT (`SeqScan ≡ IndexScan ≡ CostPlan`).
3. Phase 3 multi-node DST passes for GIN online backfill, `PL/pgSQL` `EXCEPTION` blocks under conflicts and `commit_unknown_result`, and `ATTACH`/`DETACH PARTITION`.
4. Production operations verified: TLS, roles/RBAC/RLS, Kubernetes deployment, FDB 8.0 backup/restore + `range_digest` verification, and v1.0 soak certification across Blood DST, `fdbserver` simulation, and real-cluster Jepsen chaos.
