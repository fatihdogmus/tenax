# Versions

Every version Tenax is pinned to, and where. Check that a version exists before pinning it, and change all its places in
the same change.

## Software

| What | Version | Pinned by | Where |
|---|---|---|---|
| Blood | 0.0.22 | release archive, SHA-256 `f2189452575967f00d754e8a9c67dc6a915f9d8e8110b65514dcf52547e20b7b` | `workspace.blood`, `.github/workflows/ci.yaml`, `AGENTS.md` (skill) |
| Blood packages `pg` (with `tls`), `toml`, `verify` | tag `v0.0.22` | commit `0d07ddcf89721ce27cff19f8a346029fc0f28937` | `package.lock` |
| PostgreSQL server and `psql` | 18.6 | image `postgres:18.6@sha256:e3d24f6906d0760bf4da0dae872415391ededefad23fd471c47dc53b0ddf3c42` | `testkit/oracle/Dockerfile`, `testkit/psql.blood` |
| PostgreSQL source | 18.6 | `postgresql-18.6.tar.bz2`, SHA-256 `555610c24d53e4316da5b7d3fc25c279d96856d5e0e23ee308c328c5fa881d9f` | `testkit/oracle/Dockerfile` |
| PostgreSQL regression suite | 18.6 | one SHA-256 for each file | `third_party/postgres-regress.sha256` |
| PostgreSQL isolation suite | 18.6 | one SHA-256 for each file | `third_party/postgres-isolation.sha256` |
| Hermitage, `postgres.md` | commit `f029bec8e32af6a9506508638fdf74ef61286225` | adapted once by hand, not downloaded | `testkit/hermitage/` |
| libpg_query | 18.1.0, with the grammar of PostgreSQL 18.6 | source archive, SHA-256 `2d3486cf6a9d3955b53e66235db39d62b54216c820cd392ab66dc842c5b1316d` | `parser-ffi/libpg_query.sha256`, `parser-ffi/README.md`, `.github/workflows/ci.yaml` |
| FoundationDB | 8.0.1, API version 800 | image `foundationdb/foundationdb:8.0.1@sha256:8ee19baa1a9f8232d52423971901a0e72e9910aa05f2a3130813cef86fe5e569` | `compose.yaml` |

PostgreSQL and libpg_query move together, because the parser must have the grammar of the server
([ADR-0075](decisions/0075-postgresql-18-6.md)). FoundationDB marks 8.0.1 as a pre-release.

## CI

| What | Version | Pinned by |
|---|---|---|
| Runner | `ubuntu-24.04` | name; GitHub updates its contents |
| `actions/checkout` | v7.0.1 | commit `3d3c42e5aac5ba805825da76410c181273ba90b1` |
| `actions/cache` | v6.1.0 | commit `55cc8345863c7cc4c66a329aec7e433d2d1c52a9` |
| `actions/upload-artifact` | v7.0.2 | commit `cf430e030ddbb5b0abf93d22962f4752f3646cd9` |

## Not pinned

- Clang, `make`, `curl`, `diff` and Docker come from the machine. The development machine has Clang 21.1.8, make 4.4.1, Docker 29.1.3 and
  Compose 5.8.1.
- The PostgreSQL image adds a compiler from Debian to build the regression suite's helper library and `isolationtester`. The server and `psql` are not
  built from source.

## Used once

Gitea 28.5.0 and Keycloak 26.8.2 were used for [audit/application-sql.md](audit/application-sql.md), which has their digests. Milestone 7 pins
its own.
