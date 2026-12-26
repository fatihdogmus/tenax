# keys: reading rows by their key

**Question:** How long does one client wait for rows that the primary key finds?

This is the most common work of an application. Tenax must ask FoundationDB for every row, and PostgreSQL has the table in its own memory, so PostgreSQL has the advantage here.

## How it is run

```sh
testkit/out/testkit-bench bench --tenax testkit/out/tenax --only keys
```

Do the [steps before it](../README.md#run-the-benchmarks) first. The runner sends each statement to Tenax and to PostgreSQL, over one connection with the simple protocol. The table has 100,000 rows:

```sql
CREATE TABLE bench_rows (id int4 PRIMARY KEY, shuffled int4, name text);
```

| Statement | What it shows |
|---|---|
| one row by its key | The least that any statement costs: parsing, planning, a read version and one read |
| 100 rows next to each other | The cost of a small range |
| a tenth of the table, by a range of keys | How fast rows flow once the read has begun |
| the first row in key order, the last row in key order | Whether `ORDER BY id LIMIT 1` reads one row or the whole table |
| the whole table | How fast 100,000 rows are read and sent |

The exact statements are in [postgres.md](postgres.md).

## Results

[The trend](trend.md), [PostgreSQL's reference](postgres.md), and one page for each run in `runs/`.
