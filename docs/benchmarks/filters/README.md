# filters: filters and sorts without a key

**Question:** How long does a statement take that must look at every row?

The table has no index on the columns used here, in neither database. So this measures reading the table, comparing and sorting.

## How it is run

```sh
testkit/out/testkit-bench bench --tenax testkit/out/tenax --only filters
```

Do the [steps before it](../README.md#run-the-benchmarks) first. The runner sends each statement to Tenax and to PostgreSQL, over one connection with the simple protocol. The table is that of [keys](../keys/README.md#how-it-is-run). Its column `shuffled` holds every number from 0 to 99,999 once, in another order than the key.

| Statement | What it shows |
|---|---|
| a filter that finds one row | Reading and comparing 100,000 rows, and sending almost nothing |
| a filter that finds half of the table | The same, plus sending 50,000 rows |
| a text pattern that finds one row in 100 | The cost of `LIKE` |
| the first match, near the end of the table | `LIMIT 1` above a filter. It should not take longer than the same filter without `LIMIT` |
| the first 10 rows in another order | Sorting when only the first rows are wanted |
| the whole table in another order | Sorting and sending 100,000 rows |

The exact statements are in [postgres.md](postgres.md).

## Results

[The trend](trend.md), [PostgreSQL's reference](postgres.md), and one page for each run in `runs/`.
