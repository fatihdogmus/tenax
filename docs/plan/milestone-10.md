# Milestone 10: Pure-Blood FDB 8.0 Wire Client (`tenax-fdb-wire`) & Full-Stack `fdbserver` 8.0 Simulation

[Back to the plan](README.md)

**Runs as a parallel track.** It depends only on the `KvStore` interface and the Milestone 4 suites, so it may start after Milestone 4 and run alongside Phases 2 and 3. No Phase 3 milestone waits for it except [Milestone 14.4](milestone-14.4.md).

| Part | What it builds | Afterwards |
|---|---|---|
| [10.1](milestone-10.1.md) | Tenax inside FoundationDB's own simulator | SQL and the real storage code are tested together under FoundationDB's own faults |
| [10.2](milestone-10.2.md) | A FoundationDB client written in Blood | Tenax can run without FoundationDB's C library, and its network can be simulated down to TCP |

The two parts share no code, and neither needs the other: the client of 10.2 [cannot run inside the simulator](../decisions/0004-fdbserver-simulator-bridge.md). So they can be built in either order or at the same time. 10.1 is much smaller, and finds mistakes in what already ships.
