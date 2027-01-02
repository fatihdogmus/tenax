# Versions

Every version Tenax is pinned to, and where. Check that a version exists before pinning it, and change all its places in
the same change.

## Software

| What | Version | Pinned by | Where |
|---|---|---|---|
| Blood | 0.0.30 | release archive for x86-64, SHA-256 `634709a5df3dcea0b6922ad6d48c426cfe92987f1457c4a13e678ab4915cf1ab` | `workspace.blood`, `.github/actions/tools/action.yaml`, `AGENTS.md` (skill) |
| Blood for arm64 | 0.0.30 | release archive, SHA-256 `db755c912a1de54152ba1cb7bebcc0cf7266356416df4f29e650df3bae96a387` | `.github/actions/tools/action.yaml` |
| Blood packages `pg` (with `crypto` and `tls`), `syntax`, `toml`, `verify` | tag `v0.0.30` | commit `c28f09053cb2fdabfd3bd6ee6aa8222ad3614309` | `package.lock` |
| PostgreSQL server and `psql` | 18.6 | image `postgres:18.6@sha256:e3d24f6906d0760bf4da0dae872415391ededefad23fd471c47dc53b0ddf3c42` | `testkit/oracle/Dockerfile`, `testkit/drivers/Dockerfile`, `testkit/bench/sysbench.Dockerfile`, `testkit/regression/psql.blood`, `compose.bench.yaml` |
| PostgreSQL source | 18.6 | `postgresql-18.6.tar.bz2`, SHA-256 `555610c24d53e4316da5b7d3fc25c279d96856d5e0e23ee308c328c5fa881d9f` | `testkit/oracle/Dockerfile`, `testkit/drivers/Dockerfile` |
| PostgreSQL regression suite | 18.6 | one SHA-256 for each file | `third_party/postgres-regress.sha256` |
| PostgreSQL isolation suite | 18.6 | one SHA-256 for each file | `third_party/postgres-isolation.sha256` |
| PostgreSQL catalog headers and data, `src/include/catalog` | 18.6 | one SHA-256 for each file | `third_party/postgres-catalog.sha256` |
| PostgreSQL, `src/common/saslprep.c` | 18.6 | SHA-256 `a47ab6c21ce2a2ae4b8027108bf340d7a714d940d152774d2b9cc3fad31af998` | `testkit/tables/unicode_tables.blood` |
| Unicode data | 16.0.0, as in PostgreSQL 18.6 | SHA-256 of `UnicodeData.txt` `ff58e5823bd095166564a006e47d111130813dcf8bf234ef79fa51a870edb48f`, and of `CompositionExclusions.txt` `89e83cf9cc8bef6c1f8bf77e42cf6f0341dfa42e66261f4dbe9b492e7a23c8ee` | `testkit/tables/unicode_tables.blood` |
| Hermitage, `postgres.md` | commit `f029bec8e32af6a9506508638fdf74ef61286225` | adapted once by hand, not downloaded | `testkit/hermitage/` |
| libpg_query | 18.1.0, with the grammar of PostgreSQL 18.6 | source archive, SHA-256 `2d3486cf6a9d3955b53e66235db39d62b54216c820cd392ab66dc842c5b1316d` | `pkg/parser-ffi/libpg_query.sha256`, `pkg/parser-ffi/README.md`, `.github/actions/tools/action.yaml` |
| FoundationDB | 8.0.1, API version 800 | image `foundationdb/foundationdb:8.0.1@sha256:8ee19baa1a9f8232d52423971901a0e72e9910aa05f2a3130813cef86fe5e569` | `compose.yaml`, `compose.faults.yaml`, `compose.bench.yaml` |
| FoundationDB's C client `libfdb_c` and its headers | 8.0.1, API version 800 | release files for x86-64 and arm64, one SHA-256 for each | `pkg/fdb-ffi/libfdb_c.sha256`, `pkg/fdb-ffi/README.md`, `pkg/fdb-ffi/shim.c`, `.github/actions/tools/action.yaml` |
| FoundationDB's `fdbserver` and `fdbcli`, only for tests | 8.0.1, the version of the client | release files for x86-64 and arm64, one SHA-256 for each | `testkit/foundationdb.sha256`, `testkit/README.md`, `.github/actions/fdbserver/action.yaml` |
| HAProxy, the [one address](architecture.md#how-clients-reach-a-server) | 3.4.10, the line with long-term support | image `haproxy:3.4.10@sha256:8d21e6334057c422ccebaed3d02a5c477569fa7bb2580c5d44185c07dd358bad` | `compose.servers.yaml`, `compose.faults.yaml`, `compose.bench.yaml` (twice) |
| PgBouncer, optional | 1.26.2 | image of the CloudNativePG project, `ghcr.io/cloudnative-pg/pgbouncer:1.26.2@sha256:8de393efefa500815547af9008474a8af5ae7b1d50ef2197a027443c345d7b28` | `compose.servers.yaml` |
| Ubuntu, where the [image of Tenax](choices.md#a-chiselled-image) is put together | 26.04 | image `ubuntu:26.04@sha256:a8417def3fc37c2d8cf513fe69ef871d415a45a27847779fae461c5047710edd` | `deploy/Dockerfile` |
| `chisel`, which picks the files for it, not in the image | 1.5.1, AGPL 3.0 | release files for x86-64 and arm64, one SHA-256 for each | `deploy/Dockerfile` |
| Canonical's lists of these files, for Ubuntu 26.04 | commit `479012c3b11526620f97fc0295d6a120afa69db1` | the commit | `deploy/Dockerfile` |

The C library, zlib and the time zones in the image of Tenax are not pinned: each build takes the newest from Ubuntu 26.04. The program is built outside of the image, on a machine whose C library
is not newer than that of Ubuntu 26.04.

PostgreSQL and libpg_query move together, because the parser must have the grammar of the server
([ADR-0075](decisions/0075-postgresql-18-6.md)). FoundationDB marks 8.0.1 as a pre-release.

## Drivers for tests

They are only in the image of the [driver tests](../testkit/README.md#real-drivers), never in Tenax. All pins are in `testkit/drivers/Dockerfile`, except
those of the Rust crates.

| What | Version | Pinned by | Licence |
|---|---|---|---|
| `psql` and `libpq` | 18.6 | the PostgreSQL image above | PostgreSQL License |
| PostgreSQL JDBC driver | 42.7.15 | `postgresql-42.7.15.jar`, SHA-256 `9776fca62dfc84f312d5c1aff9791f6f3cf56d518a8eca4a3a8dca7a95ef8881` | BSD 2-Clause |
| `psycopg` | 3.3.11 | wheel, SHA-256 `df7bcaeacddfe33dd05bf8d83b1ea575af3a1f79346f6a675f5f78d32eccc94e` | LGPL 3.0 only |
| `tokio-postgres` | 0.7.19 | checksum in `testkit/drivers/tokio/Cargo.lock` | MIT or Apache 2.0 |
| `tokio`, `futures-util` | 1.55.0, 0.3.34 | checksums in `testkit/drivers/tokio/Cargo.lock`, which also pins everything they need. All of it may be used under MIT or Apache 2.0, a few parts together with Unicode 3.0 | MIT; MIT or Apache 2.0 |
| Rust | 1.100.1 | image `rust:1.100.1-slim-trixie@sha256:ad7ede69a91f2774ba938f9beeb7971568f056854f269b7be7b27cfb4d72062e` | Only builds |
| Java (Eclipse Temurin) | 25.0.5.1+2 | image `eclipse-temurin:25.0.5.1_2-jdk-noble@sha256:4b8048a40721206a8880e8cd3a6a699fb3d94be4afb5c8ff587bbd8b303149a1` | GPL 2 with Classpath Exception |

## Recorded applications

Only `testkit/apps/record.py` makes recordings from them; [`testkit replay-app`](../testkit/README.md#recorded-applications) replays the saved file and needs no application image.

| What | Version | Pinned by | Where | Licence |
|---|---|---|---|---|
| Gitea, for [recorded applications](../testkit/README.md#recorded-applications) | 28.5.0, source commit `e8593fc0200c32cf9a6511de73fe87d93f8fceb2` | image `gitea/gitea@sha256:619803f3608fee9d3689e7747343f09ca341230a0c32122740802609b097fa3d` | `testkit/apps/record.py`, `docs/audit/application-sql.md` | MIT |
| Keycloak, for [recorded applications](../testkit/README.md#recorded-applications) | 26.8.2, source commit `e514445f9dcdabc5bdcf67cab56c1e49655de067` | image `quay.io/keycloak/keycloak@sha256:8671e6d0c04be1cbad611282a4f01180c548af08a2b028686b00245e90c24406` | `testkit/apps/keycloak.py`, `testkit/apps/test_keycloak.py`, `docs/audit/application-sql.md` | Apache 2.0 |
| Temporal, for [recorded applications](../testkit/README.md#recorded-applications) | 1.33.0, source commit `27a8c6b8ba594e23f2664f08d59dc4c5255c8c5b` | image `temporalio/server@sha256:186e82429c2c22489a82cd1ef38f22b101d3b9e06a4e1d88b662061587182518` | `testkit/apps/temporal.py`, `testkit/apps/test_temporal.py` | MIT |
| Temporal admin tools, for [recorded applications](../testkit/README.md#recorded-applications) | 1.33.0, source commit `27a8c6b8ba594e23f2664f08d59dc4c5255c8c5b` | image `temporalio/admin-tools@sha256:6a92ffde3fd4d949204e3216b0c749bcc536b2902ec808ea665059762fcca27f` | `testkit/apps/temporal.py`, `testkit/apps/test_temporal.py` | MIT |
| Redmine, for [recorded applications](../testkit/README.md#recorded-applications) | 7.0.4 | image `redmine@sha256:2685256daeb2d44719ea85312ff86862735459d36137a0e35ef32bfab5f8d128` | `testkit/apps/redmine.py`, `testkit/apps/test_redmine.py`, `testkit/apps/rate.py` (recording made anew on a developer machine or in CI, never stored or distributed) | GPL 2 |
| Nextcloud, for [recorded applications](../testkit/README.md#recorded-applications) | 35.0.4 | image `nextcloud@sha256:83198f8963964ecc32e373af91b18f3b19600c51afd9d3ec908d52099c22def8` | `testkit/apps/nextcloud.py`, `testkit/apps/test_nextcloud.py`, `testkit/apps/rate.py` (recording made anew on a developer machine or in CI, never stored or distributed) | AGPL 3 |
| Temporal Python SDK, for recording | 1.38.0 | wheel, SHA-256 `699b5037cb0d75c87af0069f5a7ec562dd75ddde2554d8826145bdcef3d625e8` | `testkit/apps/temporal-requirements.txt`, `testkit/apps/temporal_workflows.py` | MIT |
| `nexus-rpc`, with the Temporal SDK | 1.6.0 | wheel, SHA-256 `a8220f62bd7cccdb9ab60a01bc2c095d1a9cc6a0ec65075efbad557554e339f6` | `testkit/apps/temporal-requirements.txt` | MIT |
| `protobuf`, with the Temporal SDK | 7.37.1 | wheel, SHA-256 `bd78ca54d30a0569dafd4230d20891906145c06a98343e83bf71b186fca81417` | `testkit/apps/temporal-requirements.txt` | BSD 3-Clause |
| `types-protobuf`, with the Temporal SDK | 7.37.0.20261227 | wheel, SHA-256 `1ee0f0ff11c320ee7427c581fd06fed15f88068518e6ec247f74524e47f36fb6` | `testkit/apps/temporal-requirements.txt` | Apache 2.0 |
| `typing-extensions`, with the Temporal SDK | 4.16.0 | wheel, SHA-256 `481caa481374e813c1b176ada14e97f1f67a4539ce9cfeb3f350d78d6370c2e8` | `testkit/apps/temporal-requirements.txt` | PSF 2.0 |

## Benchmarks

Only [`testkit bench-cluster`](benchmarks/others/README.md) uses them. Java is the one of the drivers above. A wrong checksum fails the build of BenchBase's image and of sysbench's image.
The other Java libraries, which BenchBase's own build downloads, have exact versions but no checksum of ours, which the owner accepted.

| What | Version | Pinned by | Where | Licence |
|---|---|---|---|---|
| BenchBase | commit `33c00473807ebd49304d114a6d769d2d2b2bbb34` | source archive, SHA-256 `804c9b3018f2f230f4ebbb5d0ebfed28ca417650037736f13fe9212d406fc4bc` | `testkit/bench/benchbase.Dockerfile`, `testkit/bench/cluster/rivals_types.blood` | Apache 2.0 |
| HSQLDB, in which BenchBase describes its tables | 2.7.4, the version that BenchBase asks for | `hsqldb-2.7.4.jar`, SHA-256 `5fab2bb4384ac06b762638c8fa2740c944b8d080e4796c0c6c2af8b90dd4e5ad` | `testkit/bench/benchbase.Dockerfile`, `testkit/bench/cluster/rivals_run.blood` | BSD |
| sysbench | 1.0.20+ds-7 | `sysbench_1.0.20+ds-7_amd64.deb`, SHA-256 `153583af3e01787d4150c943d25acb741f4a7344dda29d241ed6d527424a920f` | `testkit/bench/sysbench.Dockerfile` | GPL-2.0-or-later |
| `libluajit-5.1-2` | 2.1.0+openresty20250117-2 | `libluajit-5.1-2_2.1.0+openresty20250117-2_amd64.deb`, SHA-256 `bff40b395d3036deb69e55d25ccf780e01b4e874c7738bea3e1a824be01c3f09` | `testkit/bench/sysbench.Dockerfile` | MIT |
| `libluajit-5.1-common` | 2.1.0+openresty20250117-2 | `libluajit-5.1-common_2.1.0+openresty20250117-2_all.deb`, SHA-256 `4e3434e50f7a5b54454217e18bd7ce0c03296d21bcb4f2e0ad8d44dbcc7b3f4f` | `testkit/bench/sysbench.Dockerfile` | MIT |
| `libaio1t64` | 0.3.113-8+b1 | `libaio1t64_0.3.113-8+b1_amd64.deb`, SHA-256 `490c8a2d116001a5f3b0a6d7a7aabf6a7b629366590dc5c3f75b078e931dd129` | `testkit/bench/sysbench.Dockerfile` | LGPL-2.1-or-later |
| `mysql-common` | 5.8+1.1.1 | `mysql-common_5.8+1.1.1_all.deb`, SHA-256 `a4e36be39be45d6f5267ac71b92d7eecd40a15f25d52a0bfb9c5eaca1b90e534` | `testkit/bench/sysbench.Dockerfile` | GPL-2.0-or-later |
| `libmariadb3` | 11.8.10+ds-0+deb13u1 | `libmariadb3_11.8.10+ds-0+deb13u1_amd64.deb`, SHA-256 `3b369e2ccfcf7477021874d8ef25816ec2685a99994e4b1041f67934bfc95d80` | `testkit/bench/sysbench.Dockerfile` | LGPL-2.0-or-later |
| `mariadb-common` | 11.8.10+ds-0+deb13u1 | `mariadb-common_11.8.10+ds-0+deb13u1_all.deb`, SHA-256 `f4a2e66456dbc983f7c26514896e656e11f61a2e25bf5eca56d06700b26c5644` | `testkit/bench/sysbench.Dockerfile` | GPL-2.0 (configuration files only) |
| CockroachDB | v26.4.3 | image `cockroachdb/cockroach:v26.4.3@sha256:e65ed42aecf4ff3090301a06c3bfcc1e7a079bc97878cefb844b7b811f40c764` | `compose.bench.yaml` | CockroachDB Software License, [our reading](choices.md#the-databases-to-beat) |
| YugabyteDB | 2026.1.3.3-b3 | image `yugabytedb/yugabyte:2026.1.3.3-b3@sha256:5a7ac6780b76cc4953b5d1eabf9112c77d551a3eaf1af08742181c2e40919383` | `compose.bench.yaml` | Apache 2.0, and Polyform Free Trial for the parts that manage clusters |

## CI

| What | Version | Pinned by |
|---|---|---|
| Runner | `ubuntu-24.04`, and `ubuntu-24.04-arm` for arm64 | name; GitHub updates its contents |
| `actions/checkout` | v7.0.1 | commit `3d3c42e5aac5ba805825da76410c181273ba90b1` |
| `actions/cache` | v6.1.0 | commit `55cc8345863c7cc4c66a329aec7e433d2d1c52a9` |
| `actions/upload-artifact` | v7.0.2 | commit `cf430e030ddbb5b0abf93d22962f4752f3646cd9` |

## Not pinned

- Clang, `make`, `curl`, `diff`, `setpriv` and Docker come from the machine. The development machine has Clang 21.1.8, make 4.4.1, Docker 29.1.3 and
  Compose 5.8.1.
- The PostgreSQL image adds a compiler from Debian to build the regression suite's helper library and `isolationtester`. The server and `psql` are not
  built from source.
- The image of the drivers adds Debian's Python 3.13, and a compiler for the `libpq` program.
