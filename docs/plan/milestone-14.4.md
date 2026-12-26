# Milestone 14.4: v1.0 Certification

[Back to Milestone 14](milestone-14.md)

No new features. Everything that was shown piece by piece is shown once more together, on the build that is released.

* **v1.0 Certification Soak:** Long-running multi-node certification combining Blood DST, `fdbserver` 8.0 Buggify simulation, real-cluster Jepsen partition chaos (on `tenax-fdb-wire`), TPC-C, and full Django/SQLAlchemy/application suites.
* **v1.0 benchmark report:** Repeat every benchmark in [docs/benchmarks](../benchmarks/README.md), including the performance-under-faults run with phases 1–6 in one continuous run, and publish it next to the CockroachDB and YugabyteDB reference numbers.
* **The security review** of the whole code, and the [known limits](risks.md) brought up to date for users.

## Exit criteria

* [ ] The performance-under-faults run passes phases 1–6, the owner's performance targets are met, and the v1.0 benchmark report is published.
* [ ] v1.0 certification soak completes with zero data-integrity, serializability, or partition-recovery violations, on both Linux x86-64 and arm64, against an FDB 8.0.x release that is not marked as a pre-release.
* [ ] Every finding of the security review is fixed, or the owner has accepted it.
