# Tenax beside CockroachDB, YugabyteDB and PostgreSQL

**Question:** How far is Tenax from [the databases to beat](../../choices.md#the-databases-to-beat)?

All four run the same statements on the same 100,000 rows, one after the other, on the [same machine](../README.md#2-where-runs-happen). `pgbench` 18.6 measures the time for all of them.

## Results

2026-12-26, Tenax at commit `2d355be`. Each cell is the mean of two rounds of 10 seconds, with both rounds in brackets.

| Transactions per second, more is better | Tenax | CockroachDB | YugabyteDB | PostgreSQL |
|---|---|---|---|---|
| reads by key, 1 client | 1,140 (1,163, 1,117) | 1,906 (1,940, 1,872) | 2,542 (2,961, 2,124) | 12,689 (12,485, 12,893) |
| reads by key, 8 clients | 6,923 (6,919, 6,928) | 14,676 (14,784, 14,569) | 15,989 (15,960, 16,017) | 84,146 (85,655, 82,637) |
| reads by key, 32 clients | 16,714 (16,882, 16,546) | 44,061 (44,069, 44,052) | 49,034 (50,371, 47,697) | 206,402 (210,307, 202,496) |
| inserts of one row, 1 client | 358 (315, 402) | 570 (608, 532) | 823 (842, 804) | 2,475 (2,427, 2,522) |
| inserts of one row, 8 clients | 2,158 (2,224, 2,091) | 3,694 (3,479, 3,910) | 4,924 (4,933, 4,915) | 11,015 (11,332, 10,698) |
| inserts of one row, 32 clients | 5,766 (5,804, 5,728) | 10,121 (9,861, 10,382) | 11,495 (11,509, 11,481) | 32,835 (34,534, 31,136) |

No transaction failed or was tried again.

| Mean of 30 runs in ms, less is better | Tenax | CockroachDB | YugabyteDB | PostgreSQL |
|---|---|---|---|---|
| a filter that finds one row | 125 | 60 | 67 | 7 |
| a filter that finds half of the table | 193 | 80 | 119 | 26 |
| a text pattern that finds one row in 100 | 137 | 61 | 77 | 19 |
| the first 10 rows in another order | 125 | 57 | 110 | 13 |
| the whole table in another order | 353 | 139 | 186 | 86 |
| the whole table | 289 | 90 | 116 | 42 |

**In short:** Tenax does between a third and two thirds of what the other two do for small statements. Large queries take two to three times as long as on CockroachDB, and one to two and a half times as long as on YugabyteDB.

## What to improve next

1. **FoundationDB's storage engine matters for large queries.** The same Tenax on each engine, two passes with a fresh store each time:

   | | `ssd-rocksdb-v1` | `ssd-redwood-1` | `ssd` | `memory` |
   |---|---|---|---|---|
   | a filter that finds one row, ms | 138 (132 to 147) | 80 (73 to 94) | 76 (71 to 85) | 68 (64 to 71) |
   | the whole table, ms | 318 (293 to 354) | 268 (223 to 324) | 256 (234 to 283) | 241 (226 to 255) |
   | reads by key per second, 32 clients | 14,285 (13,836, 14,733) | 14,426 (17,148, 11,705) | 14,445 (14,901, 13,989) | 16,805 (17,006, 16,603) |
   | inserts of one row per second, 32 clients | 4,770 (5,087, 4,453) | 4,888 (5,341, 4,434) | 4,237 (4,529, 3,945) | 4,857 (4,931, 4,784) |

   RocksDB takes nearly twice as long to read all rows. For small statements, the engines do not differ by more than the noise. Two settings of FoundationDB did not help: keeping RocksDB's iterators for the next read (`--knob_rocksdb_read_range_reuse_bounded_iterators=true`), and writing its memory to files early (`--knob_rocksdb_write_buffer_size=1048576`), which made it slower. The [other benchmarks](../README.md) use `memory`.
2. **Many clients at once:** one task handles all sockets of a server ([measured](../clients/runs/2026-12-26T1604-391c228607a9.md#what-to-improve-next)).
3. **Large answers:** the whole table takes twice as long as a filter that reads all of it, so making and sending the answer costs as much as reading.

## What is not equal

* **Every database is one node with one copy of the data.** CockroachDB's documentation says that a single node is not meant for performance tests. All three distributed databases are built for several machines, where a statement also waits for the network. This comparison shows what a statement costs, not how a cluster behaves.
* **Every commit waits for the disk.** YugabyteDB does not do that by default, so it runs with `durable_wal_write=true`. Without it, one round of inserts gave 1,948, 10,824 and 21,043 per second for 1, 8 and 32 clients.
* **Isolation:** each one has its default. Tenax is always strictly serializable, CockroachDB is serializable, YugabyteDB and PostgreSQL are at `READ COMMITTED`.
* **YugabyteDB spreads a primary key by its hash,** which is its default. The other three keep rows in the order of the key.
* **Processes:** Tenax's data is in another process, FoundationDB. No database has a limit on processors or memory.
* Two short rounds on a virtual machine that is not quite alone: differences below about 20% mean little.

## How to repeat it

Run everything from the root of the repository, and stop other work first. [Build Tenax](../README.md#run-the-benchmarks) at the commit you want to measure. Run one database after the other, and remove each one before the next. Only PostgreSQL stays while Tenax is loaded, because it makes the rows.

**1. Define the measurement** in a `bash` shell. It is the same for all:

```sh
ROWS="CREATE TABLE bench_rows (id int4 PRIMARY KEY, shuffled int4, name text)"
CROWD="CREATE TABLE bench_crowd (id int4 PRIMARY KEY, name text)"
FILL="INSERT INTO bench_rows SELECT i, (i * 7919) % 100000, 'row ' || i::text || ' of the benchmark, with some more text' FROM generate_series(1, 100000) AS g(i)"

client() {
  docker run --rm --interactive --network "$NETWORK" --volume "$PWD/testkit/bench/scripts:/bench:ro" postgres:18.6 "$@"
}

measure() {
  for round in 1 2; do for script in read insert; do for clients in 1 8 32; do
    client psql $SERVER --quiet --command "$EMPTY bench_crowd" "$DATABASE"
    client pgbench $SERVER --no-vacuum --protocol prepared --client $clients --jobs $((clients < 8 ? clients : 8)) \
      --time 10 --max-tries 10 --define rows=100000 --define n=0 --file /bench/$script.sql "$DATABASE"
  done; done; done
  for query in \
    "SELECT * FROM bench_rows WHERE shuffled = 50000;" \
    "SELECT * FROM bench_rows WHERE shuffled < 50000;" \
    "SELECT * FROM bench_rows WHERE name LIKE '%77 of the benchmark%';" \
    "SELECT * FROM bench_rows ORDER BY shuffled LIMIT 10;" \
    "SELECT * FROM bench_rows ORDER BY shuffled;" \
    "SELECT * FROM bench_rows;"
  do
    printf '%s\n' "$query" | client pgbench $SERVER --no-vacuum --client 1 --transactions 30 --file - "$DATABASE"
  done
}
```

**2. PostgreSQL 18.6**

```sh
docker run --detach --name compare-postgres --shm-size 1g --env POSTGRES_HOST_AUTH_METHOD=trust \
  --env "POSTGRES_INITDB_ARGS=--no-locale --encoding=UTF8" postgres:18.6
sleep 10
NETWORK=container:compare-postgres SERVER="-h 127.0.0.1 -p 5432 -U postgres" DATABASE=postgres EMPTY=TRUNCATE
client psql $SERVER -c "$ROWS" -c "$CROWD" -c "$FILL" -c "ANALYZE bench_rows" "$DATABASE"
measure
```

**3. Tenax on FoundationDB 8.0.1.** The rows come from PostgreSQL, because Tenax has no `generate_series` in `FROM` yet. The folder `testkit/out` is ignored by Git.

```sh
printf '"postgres" "" superuser\n' > testkit/out/compare-users
printf 'compare:compare@127.0.0.1:4690\n' > testkit/out/compare-cluster
docker run --detach --name compare-fdb --network host --env FDB_NETWORKING_MODE=host --env FDB_LISTEN_IP=127.0.0.1 \
  --env FDB_PORT=4690 --env FDB_CLUSTER_FILE_CONTENTS=compare:compare@127.0.0.1:4690 --volume /var/fdb/data \
  foundationdb/foundationdb:8.0.1
sleep 8
docker exec compare-fdb fdbcli --exec "configure new single ssd-rocksdb-v1"
ulimit -S -n 4096
testkit/out/tenax serve --users testkit/out/compare-users --cluster-file testkit/out/compare-cluster \
  --fdb-library pkg/fdb-ffi/libfdb_c/libfdb_c.so --listen 127.0.0.1:15440 --login trust 2> testkit/out/compare-log &
sleep 10
LINES="SELECT 'INSERT INTO bench_rows VALUES ' || string_agg(format('(%s, %s, %L)', id, shuffled, name), ', ' ORDER BY id) || ';' FROM bench_rows GROUP BY (id - 1) / 1000"
NETWORK=host SERVER="-h 127.0.0.1 -p 15440 -U postgres" DATABASE=postgres EMPTY=TRUNCATE
client psql $SERVER -c "$ROWS" -c "$CROWD" "$DATABASE"
docker exec compare-postgres psql -U postgres -At -c "$LINES" | client psql $SERVER --quiet "$DATABASE"
measure
kill %1
docker rm --force --volumes compare-fdb compare-postgres
```

**4. CockroachDB v26.4.3.** One node for tests needs no licence key. The network has no way out, and reports to the vendor are off, which the licence allows for this use.

```sh
docker network create --internal compare
docker run --detach --name compare-cockroach --network compare --env COCKROACH_SKIP_ENABLING_DIAGNOSTIC_REPORTING=true \
  --volume /cockroach/cockroach-data cockroachdb/cockroach:v26.4.3 start-single-node --insecure
sleep 12
NETWORK=container:compare-cockroach SERVER="-h 127.0.0.1 -p 26257 -U root" DATABASE=defaultdb EMPTY=TRUNCATE
client psql $SERVER -c "$ROWS" -c "$CROWD" -c "$FILL" -c "ANALYZE bench_rows" "$DATABASE"
measure
docker rm --force --volumes compare-cockroach
```

**5. YugabyteDB 2026.1.3.3**

```sh
docker volume create compare-yugabyte
docker run --rm --user root --volume compare-yugabyte:/data yugabytedb/yugabyte:2026.1.3.3-b3 chown 10001 /data
docker run --detach --name compare-yugabyte --hostname compare-yugabyte --network compare \
  --volume compare-yugabyte:/home/yugabyte/yb_data yugabytedb/yugabyte:2026.1.3.3-b3 bin/yugabyted start --insecure \
  --base_dir=/home/yugabyte/yb_data --background=false --ui=false --callhome=false --tserver_flags=durable_wal_write=true
sleep 60
NETWORK=container:compare-yugabyte SERVER="-h compare-yugabyte -p 5433 -U yugabyte" DATABASE=yugabyte EMPTY="DELETE FROM"
client psql $SERVER -c "$ROWS" -c "$CROWD" -c "$FILL" -c "ANALYZE bench_rows" "$DATABASE"
measure
docker rm --force --volumes compare-yugabyte
docker volume rm compare-yugabyte
docker network rm compare
```
