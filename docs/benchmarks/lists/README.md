# lists: long lists in `IN`

**Question:** How does the time grow with the number of items in `IN (...)`?

Applications and their libraries send such lists to load many objects at once.

## How it is run

```sh
testkit/out/testkit-bench bench --tenax testkit/out/tenax --only lists
```

Do the [steps before it](../README.md#run-the-benchmarks) first. The runner sends each statement to Tenax and to PostgreSQL, over one connection with the simple protocol. The table is that of [keys](../keys/README.md#how-it-is-run). The items are spread over the whole table and are not sorted.

| Statement | What it shows |
|---|---|
| 10, 1,000 and 10,000 keys in a list | Whether only the rows of the list are read, and what each item costs |
| 10,000 values in a list, no key | The filter alone: each of the 100,000 rows is compared with the list. If every row is compared with every item, that is up to a billion comparisons |
| every key of the table in a list | The worst case: 100,000 items and 100,000 rows |

Time includes parsing a statement of up to 700 kB. The exact statements begin as shown in [postgres.md](postgres.md), and `bench_list` in `testkit/bench/bench_plan.blood` makes the items.

## Results

[The trend](trend.md), [PostgreSQL's reference](postgres.md), and one page for each run in `runs/`.
