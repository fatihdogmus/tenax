# Milestone 4: Partition Tolerance, Failover & Rebalancing Proof (DST + Real Cluster)

[Back to the plan](README.md)

Executed early so distributed failure semantics are hardened before complex relational execution lands ([why](../choices.md#real-clusters-early)). Three parts. 4.1 needs nothing of Milestone 3 and runs beside it, and 4.2 and 4.3 [run beside each other](README.md#what-can-run-at-the-same-time):

| Part | What it builds | Afterwards |
|---|---|---|
| [4.1](milestone-4.1.md) | One address for clients: the image, HAProxy, stopping and adding servers | Several servers look like one database, and each can be replaced while clients work |
| [4.2](milestone-4.2.md) | Faults: network splits, killed and frozen processes, in simulation and on a real cluster | It is shown that no acknowledged write is lost |
| [4.3](milestone-4.3.md) | Moving data, large data, and the first benchmarks | Storage machines can be added and removed under load, and the first speeds are known |

The address comes first, because every test of 4.2 and 4.3 goes through HAProxy, as real clients do.
