# Milestone 7: Real-World Applications & Phase 1 Benchmarks

[Back to the plan](README.md)

The end of Phase 1: programs that nobody wrote for Tenax run on it, unmodified, and others can install it. Four parts. 7.1 and 7.2 run beside each other and beside [Milestone 6](milestone-6.md). 7.4 needs none of them and can come first:

| Part | What it does | Afterwards |
|---|---|---|
| [7.1](milestone-7.1.md) | Django, SQLAlchemy, Gitea, Keycloak, and moving a database from PostgreSQL | Two everyday applications work, in Go and in Java |
| [7.2](milestone-7.2.md) | Temporal, Redmine, Nextcloud, and how long real transactions last | The owner can decide whether long transactions must come earlier |
| [7.3](milestone-7.3.md) | All benchmarks of Phase 1, also under faults and next to other databases | The owner can set performance targets |
| [7.4](milestone-7.4.md) | The Helm chart, Docker Compose for trying it out, and the guides | Somebody else can install Tenax |

The benchmarks come last, because repairs for the applications can still change how the engine works.

## The first pre-release

When the owner has approved Phase 1, Tenax gets its first public version, marked as a pre-release: the program and the image for x86-64 and arm64, the Helm chart and the guides of [7.4](milestone-7.4.md), what works, and the [known limits](risks.md). It is for trying out, not for data that matters, because TLS, roles, online schema changes and tested backups come later. It promises no upgrade to the next version other than dumping the data and loading it again.
