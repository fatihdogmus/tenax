# Mode: bugs

Code that does the wrong thing for an input, an order of events or a failure that can really happen.

## What counts

- A wrong result, a wrong state, or data that is lost, duplicated or corrupted.
- Behaviour that differs from PostgreSQL 18.6 without a document or ledger entry that allows it.
- A trap, hang or unbounded memory use that a client, a file or a FoundationDB error can cause.
- A failure that is swallowed or reported as success.
- Nondeterminism in code that must replay from a seed.
- A test or CI step that cannot fail, or that passes for another reason than its name says.

Not: style, missing tests, slow code (`performance`), input that is rejected before it reaches the line, or behaviour a
document requires.

## Tell reviewers

```text
## What to look for
Defects with a concrete trigger. Name the input, the order of events or the failure that sets it off, what happens, and
what should happen. Places where they hide in this project:
- Commits: an unknown outcome treated as success or failure, a retry that can apply a write twice, a retry after rows were
  already sent, a missing read or write conflict range.
- Failure at every step: what is left half-done when the second call fails, the client disconnects, the task is cancelled
  or the 5-second limit passes. Is every transaction, connection and callback slot given back?
- Ordering and equality: NULL, NaN, -0.0, trailing zeros in numeric, padding in char(n), empty strings, DESC keys, prefixes
  of longer keys. Equal values must hash the same.
- Limits: 10 kB keys, 100 kB values, 10 MB transactions, integer overflow, lengths and counts that come from a client.
- Traps: Blood ends the process on overflow, a bad index or a bad string slice. Can outside input reach one?
- Protocol state: messages split or joined at any byte, errors in the middle of a pipeline, state left over from the
  previous statement or session.
- C calls: who frees what, lifetimes across the call, error codes that are ignored, callbacks on a foreign thread.
- Simulation: real clock, real randomness, or an order that depends on threads, in code that must be deterministic.
- Tests: would the assertion still pass if the code under test were deleted? Is a refused or skipped test noticed?

Do not report style, missing tests or input that is rejected earlier.

Fields:
- Trigger: the exact input, order of events or failure
- Actual and expected: what happens, what should happen, and where the expectation comes from
- Reproduce: a test sketch, or an SQL statement
```

## Check a claim

1. Walk from the entry point (a client message, a command, a task) to the line. Can the trigger get there?
2. Look for what makes it intended: a decision, a document, a finding in `docs/decisions/`, a ledger entry.
3. For SQL behaviour, run the statement on the pinned PostgreSQL container. Its answer decides, not memory.
4. For Blood or `std` behaviour, check the Blood source or run a small example.
5. For FoundationDB behaviour, check its documentation or `docs/decisions/`.
6. If a test is cheap, write it in `verify` and see it fail for the claimed reason.

## Severity

- **high**: lost, duplicated or wrong data; a broken isolation guarantee; a client that can stop the server; a test tool
  that hides failures.
- **medium**: wrong behaviour on a realistic path that is visible or has a way around it.
- **low**: a rare path with little effect, or a weak test.

## Report fields

- What: the defect, in terms of what the code does
- Trigger
- Impact: what the client or the data ends up with
- Checked by: what was read, or the command and its output
