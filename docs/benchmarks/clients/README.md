# clients: many clients at once

**Question:** How many transactions per second are possible, and how long does each one wait, as more clients work at the same time?

A single wait can be longer in Tenax and the server still useful, if the rate grows with the number of clients. So read the three numbers of clients together.

## How it is run

```sh
testkit/out/testkit-bench bench --tenax testkit/out/tenax --only clients
```

Do the [steps before it](../README.md#run-the-benchmarks) first. The load comes from `pgbench` 18.6, in the container of PostgreSQL. It reaches both databases in the same way, over `127.0.0.1`. For 1, 8 and 32 clients the runner calls it like this, for 10 seconds in each of three rounds:

```sh
pgbench --host 127.0.0.1 --port PORT --username postgres --no-vacuum --protocol prepared \
  --client CLIENTS --jobs CLIENTS --time 10 --max-tries 10 --log \
  --define rows=100000 --define n=0 --file SCRIPT postgres
```

It uses at most 8 threads (`--jobs`). The two scripts are in `testkit/bench/scripts/`:

| Work | Script | What it does |
|---|---|---|
| reads by key | `read.sql` | Reads one random row by its key |
| inserts of one row | `insert.sql` | Inserts one row in a transaction of its own. Clients never use the same key |

* The rate is that of the round in the middle. Each page also shows all rounds.
* The latencies come from the log of `pgbench`, which has every transaction.
* A transaction that ends in `40001` is tried again, up to 10 times. The page shows how many needed that, and how many failed in the end.
* After each round of inserts the runner counts the rows. If it is not the number that `pgbench` says, the line shows this instead of a rate.
* The processor time of a transaction is that of the whole Tenax server process, with FoundationDB's client library in it but not FoundationDB itself. It is measured only for Tenax.

## Results

[The trend](trend.md), [PostgreSQL's reference](postgres.md), and one page for each run in `runs/`.
