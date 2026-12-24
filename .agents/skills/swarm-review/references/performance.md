# Mode: performance

Code whose cost grows faster than the work needs, or that uses up something scarce: FoundationDB round trips, the 5 seconds
and 10 MB of a transaction, operating system threads, or memory. A finding names the mechanism and a realistic size.
"Could be slow" is not a finding; "one round trip per row, for as many rows as the client asks for" is.

This mode looks for wrong shapes, not for tuning. Speed targets are set only after Milestone 7.

## Before slicing

Read `docs/foundationdb.md`, `docs/execution.md`, and files 0001 and 0003 in `docs/decisions/evidence/`. Write the limits and
measured numbers that matter for the scope into `facts.md` in the run directory, each with its source, and add it to every
brief. Take them from the documents each time; they change with Blood and FoundationDB versions.

## What counts

- Reads awaited one after another that could start together, or one read per row where a range or a batch would do.
- A task that waits per client, read or lock ([ADR-0001](../../../../docs/decisions/0001-fdb-callbacks.md)), or a C call that
  blocks while many tasks are waiting.
- A transaction that stays open during work that does not need it, or can grow towards 5 seconds or 10 MB unnoticed.
- Conflict ranges wider than needed, or one key that every transaction writes.
- Whole results, files or tables held in memory where rows could pass through, and buffers without a limit.
- Allocation or copying per row or per byte on a hot path, and work repeated for every row that is the same for all.
- An algorithm that is quadratic in something a client controls.
- In tests and CI: a fixed wait where a condition would do, or work repeated for every test. In simulation, all memory a
  test ever allocates counts.

Not: small fixed sizes, code that runs once at start, anything that needs a benchmark to notice, or a cost that a decision
accepts on purpose.

## Tell reviewers

```text
## What to look for
Performance problems with a mechanism and a realistic size. For each candidate name:
- the entry point that reaches it, and how often it runs;
- what makes it grow, and a realistic upper size taken from the code, a limit or a document;
- what could make it harmless (a batch, a cache, a limit, a check earlier on) and why it does not.
Think in round trips, waiting threads, transaction time and bytes first, and in CPU second.
The facts below were measured or documented for this project. Do not report a fact itself; report code that runs into it.
Do not report micro-optimisations or anything whose size you cannot estimate.
If you see a definite bug, add one line under "Out of mode".

Fields:
- Mechanism: what is repeated, held or waited for
- Path: entry point to the cited line, and how often it runs
- Size: what grows, how far, and where that comes from
- Cost: per run, now and after the obvious fix
- Checked: what could have made it harmless

<facts.md>
```

## Check a claim

1. Walk the path from the entry point. Is it hot, or does it hold something others need?
2. Confirm the size yourself. Reject the claim if it is small and fixed.
3. Look for what makes it harmless, including limits further up.
4. Check a claim about Blood, `std` or `libfdb_c` in its source or in `docs/decisions/`.
5. Prove it by counting where that is cheap: round trips in a test store, allocations with `@budget`, or time at two sizes to
   show the growth. Give the command and the numbers.

## Severity

- **high**: a client can stall or exhaust a node, or the cost per row or statement grows on a hot path.
- **medium**: it grows on an occasional path, or is a constant multiple on a hot one.
- **low**: small but measurable.

## Report fields

- Mechanism
- Path and size
- Cost: now and after the fix
- Direction: the fix in one line
- Checked by: what was read, or the command and its numbers
