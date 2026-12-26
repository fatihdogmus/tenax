# writes: inserting, deleting and updating

**Question:** How long does one client wait until its rows are safely written?

Both databases write to the same disk and wait for it at each commit. Tenax also goes through FoundationDB's commit, which passes several of its roles.

## How it is run

```sh
testkit/out/testkit-bench bench --tenax testkit/out/tenax --only writes
```

Do the [steps before it](../README.md#run-the-benchmarks) first. The runner sends each statement to Tenax and to PostgreSQL, over one connection with the simple protocol. Each run writes other rows, so that none meets an existing key:

```sql
CREATE TABLE bench_written (id int4 PRIMARY KEY, name text);
```

| Statement | What it shows |
|---|---|
| insert one row | The cost of one commit |
| insert 1,000 rows with one statement | The cost of a row when many share a commit |
| insert 100 rows one by one in a transaction | The cost of a statement inside `BEGIN` and `COMMIT`. All are sent as one message, so no network waits are counted |
| delete 1,000 rows by a range of keys | Finding and deleting rows. The runner inserts them just before, and does not count that time |
| update one row by its key | Reading and writing one row in one commit. The row is inserted just before, as for the next one |
| update 1,000 rows by a range of keys | The cost of a changed row when many share a commit |

At the end the runner reads the whole table from both databases. If they are not equal, the run fails.

## Results

[The trend](trend.md), [PostgreSQL's reference](postgres.md), and one page for each run in `runs/`.
