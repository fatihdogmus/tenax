# Prototype (Milestone P)

Throwaway code that answers four questions before Tenax is built (see `docs/PLAN.md`, Milestone P).
It is not the start of the real code. The answers are in `docs/decisions/`:

| Question | Answer |
|---|---|
| Can Blood tasks wait for FoundationDB futures? | [0001](../docs/decisions/0001-fdb-callbacks.md) |
| Can `libpg_query` be linked, and its tree converted without unsafe code? | [0002](../docs/decisions/0002-parser-linking.md) |
| How fast is simulation in Blood's interpreter? | [0003](../docs/decisions/0003-simulation-speed.md) |
| Can Blood code run in FoundationDB's own simulator? | [0004](../docs/decisions/0004-fdbserver-simulator-bridge.md) |

What runs: `psql` → `server` (PostgreSQL's wire protocol) → `sql` (`libpg_query` 18.1.0) → `engine` →
`fdb_ffi` → FoundationDB 8.0.1.

| Package | Contents |
|---|---|
| `kv` | The storage interface, `KvStore` |
| `engine` | Runs a statement as one `KvStore` transaction |
| `sim` | An in-memory `KvStore` with FoundationDB's conflict rules, and the simulation speed tests |
| `fdb_ffi` | `KvStore` on FoundationDB, its benchmark, and the workload for FoundationDB's simulator (`sim_*`) |
| `fdb_bench` | The benchmark's `main` |
| `parser_ffi` | `libpg_query` |
| `sql` | Parse tree to `engine` statements |
| `server` | The SQL node |

## What it can do

- `CREATE TABLE` with one `integer` or `bigint` primary key and any number of `text` columns.
- `INSERT` of one row of literals, and `SELECT` of columns or `*` with `WHERE key = literal`.
- One statement per query message, each in its own transaction. There is no `BEGIN`.
- Only the simple query protocol, which is what `psql` uses. Drivers that prepare statements get an
  error.

Everything else is refused with an error. There is no password and no encryption, so it listens on
127.0.0.1 only.

## Set up

Linux x86-64 with Blood 0.0.22, Clang, `make`, `curl` and Docker with Compose. All commands on this
page run in `prototype/`. Downloads go to `third_party/` and output to `build/`, both ignored by Git.

```sh
mkdir -p build third_party/fdb/include/foundationdb third_party/libpg_query parser_ffi/third_party/libpg_query

release=https://github.com/apple/foundationdb/releases/download/8.0.1
source=https://raw.githubusercontent.com/apple/foundationdb/8.0.1/bindings/c/foundationdb
curl -fsSL -o third_party/fdb/libfdb_c.so "$release/libfdb_c.x86_64.so"
curl -fsSL -o third_party/fdb/fdbserver "$release/fdbserver.x86_64"
curl -fsSL -o third_party/fdb/fdb-headers.tar.gz "$release/fdb-headers-8.0.1.tar.gz"
curl -fsSL -o third_party/fdb/include/foundationdb/fdb_c_types.h "$source/fdb_c_types.h"
curl -fsSL -o third_party/fdb/include/foundationdb/CWorkload.h "$source/CWorkload.h"
curl -fsSL -o third_party/libpg_query-18.1.0.tar.gz https://github.com/pganalyze/libpg_query/archive/refs/tags/18.1.0.tar.gz
sha256sum -c SHA256SUMS
```

`fdbserver` and `CWorkload.h` are only for FoundationDB's simulator. The two headers come from the
source tag because the header archive lacks them.

```sh
chmod +x third_party/fdb/fdbserver
tar -xzf third_party/fdb/fdb-headers.tar.gz -C third_party/fdb/include/foundationdb
tar -xzf third_party/libpg_query-18.1.0.tar.gz -C third_party/libpg_query --strip-components=1
make -C third_party/libpg_query -j8 build
cp third_party/libpg_query/{libpg_query.a,pg_query.h,postgres_deparse.h,pg_query_scan_tokens.h} parser_ffi/third_party/libpg_query/
```

Every build, test or program that uses FoundationDB's client library needs these two variables:

```sh
export LIBRARY_PATH=$PWD/third_party/fdb LD_LIBRARY_PATH=$PWD/third_party/fdb
```

Start FoundationDB on 127.0.0.1:4550. The second command creates the database, once per volume:

```sh
docker compose up -d
docker compose exec -T fdb fdbcli --exec "configure new single ssd" --timeout 30
```

## Check and test

```sh
blood check
blood lint
blood test
```

The tests in `fdb_ffi` need the cluster. `blood test --skip-tag cluster` leaves those out.

## A psql session

```sh
blood build server.main --release -o build/server
build/server 55432 100
```

The arguments are the port and the number of clients served at once. In another terminal:

```sh
docker run --rm -it --network host postgres:18 psql "host=127.0.0.1 port=55432 user=me dbname=me"
```

```sql
CREATE TABLE users (id bigint PRIMARY KEY, name text);
INSERT INTO users VALUES (1, 'Ada');
SELECT * FROM users WHERE id = 1;
```

**Restart check.** The node keeps no state. Stop it with Ctrl-C or `kill -9`, start it again, and
repeat only the `SELECT`: the table and the row are still there. After `docker compose restart fdb`
they are too.

## Measurements

Each ADR describes its numbers. Run one measurement at a time.

**0001, waiting for futures.** The cluster must be up.

```sh
blood build fdb_bench.main --release -o build/fdb_bench
build/fdb_bench load
build/fdb_bench gets
build/fdb_bench starve block 64
build/fdb_bench starve eventfd 1024
build/fdb_bench trap
build/fdb_bench stop
```

`gets` prints the table and takes several minutes. `trap` ends with exit status 101 on purpose.

Idle connections use up threads as well. This opens idle ones to a node that serves 600 and then runs
a query. On 32 CPUs the query is answered with 508 idle connections and times out with 509:

```sh
ulimit -n 4096
build/server 55433 600 &
for idle in 508 509; do
    bash -c 'for _ in $(seq '$idle'); do exec {fd}<>/dev/tcp/127.0.0.1/55433; done
        sleep 1
        docker run --rm --network host postgres:18 \
            psql "host=127.0.0.1 port=55433 user=me dbname=me connect_timeout=5" -c "SELECT * FROM users WHERE id = 1"'
done
kill %1
```

Load through the whole node, with the node of the `psql` session running:

```sh
docker run --rm -i --network host postgres:18 sh -c 'cat > /tmp/load.sql
pgbench -n -M simple -f /tmp/load.sql -c 90 -j 8 -T 8 "host=127.0.0.1 port=55432 user=me dbname=me"' <<'SQL'
\set id random(1000, 1000000000000)
INSERT INTO users VALUES (:id, 'row');
SELECT * FROM users WHERE id = :id;
SQL
```

**0002, parsing.** Time and memory:

```sh
blood test sql -k measure --release --show-output
```

**0003, simulation speed.** A seed encodes `transactions × 1,000,000 + seed`. The first command times
one case of 1,000 transactions at five points, the second separates the engine and the history hash,
and the third runs 4 processes at once:

```sh
export BLOOD_NO_VERDICT_CACHE=1
blood test --tag bench --engine vm --seed 1000000001 --slowest 10
blood test --tag profile --engine vm --seeds 1000000001:10 --slowest 10
time bash -c 'for process in {1..4}; do blood --frozen test -k "bench n3 w8" --engine vm --seeds "$((1000000001 + process * 100)):20" --slowest 1 & done; wait'
unset BLOOD_NO_VERDICT_CACHE
```

**0004, FoundationDB's simulator.** The cluster is not used. Build the library. Blood makes no static
library from a package that links other libraries, so this builds a copy of `fdb_ffi` whose manifest
has no link section:

```sh
mkdir -p build/sim
cp -r kv fdb_ffi build/sim/
sed 's/members: .*/members: ["kv", "fdb_ffi"]/' workspace.blood > build/sim/workspace.blood
sed '/linux: Link/,/^        }/d' fdb_ffi/package.blood > build/sim/fdb_ffi/package.blood
(cd build/sim && blood build fdb_ffi --emit staticlib --emit-header ../tenax_sim.h -o ../libtenax_sim_blood.a)
clang -std=gnu17 -O2 -g -fno-omit-frame-pointer -Wall -Wextra -fPIC -Ibuild -Ithird_party/fdb/include \
    -c fdb_ffi/csrc/sim_shim.c -o build/sim_shim.o
clang -shared build/sim_shim.o build/libtenax_sim_blood.a third_party/fdb/libfdb_c.so -Wl,-z,nodelete \
    -Wl,-rpath,"$PWD/third_party/fdb" -lm -lpthread -ldl -o build/libtenax_sim.so
```

Run a seed twice, each time in an empty directory. Both runs must print the same `event_hash` and
`Unseed`:

```sh
mkdir -p build/run/a build/run/b
(cd build/run/a && ../../../third_party/fdb/fdbserver -r simulation -f ../../../fdb_ffi/sim_test.toml -s 1 -b on)
(cd build/run/b && ../../../third_party/fdb/fdbserver -r simulation -f ../../../fdb_ffi/sim_test.toml -s 1 -b on)
```

`sim_faults_test.toml` adds network faults, recoveries and reboots. ADR 0004 lists the other files.

## Clean up

```sh
docker compose down -v
rm -r build third_party parser_ffi/third_party .blood
```

## Versions and licences

| Component | Version | Licence |
|---|---|---|
| Blood | 0.0.22 | MIT |
| FoundationDB client, server, headers | 8.0.1 | Apache-2.0 |
| `foundationdb/foundationdb` image | `sha256:8ee19baa1a9f8232d52423971901a0e72e9910aa05f2a3130813cef86fe5e569` | Apache-2.0 |
| `libpg_query` | 18.1.0, with the PostgreSQL 18.6 grammar | BSD-3-Clause, PostgreSQL |

None of their code is in this repository. `SHA256SUMS` has the sums of the downloaded files.
