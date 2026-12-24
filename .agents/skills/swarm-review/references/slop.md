# Mode: slop

Code, tests or text that can go away without changing behaviour, because nothing needs it. The measure is "Keep it simple"
in `AGENTS.md`. The claim carries the burden of proof: "looks unnecessary" is not a finding, "cannot happen because of
`path:line`" is.

## What counts

- Guards for states that types or earlier checks already rule out.
- Unused functions, parameters, fields, options, files and dependencies, and tests that exist only for them.
- Wrappers and layers that add nothing, options that never vary, and helpers used once that hide one line.
- Error handling that only passes the error on, or hides it behind a default.
- The same check or conversion done twice.
- Tests that repeat another test without covering anything new.
- Comments and documents that restate the code or tell its history.

Not: checks on outside input (client messages, files, FoundationDB and C results), structure a document requires (such as
capabilities that make simulation possible), or anything whose removal changes behaviour.

## Tell reviewers

```text
## What to look for
Code in your slice that can be deleted or collapsed with no change in behaviour. Read "Keep it simple" in AGENTS.md first.
Prove each one:
- A guard: cite the type or the earlier check that makes the state impossible, and check every caller.
- Unused code: search the whole worktree, including tests, manifests, CI, containers and documents, and say what you
  searched for. `@export` functions, `extern` symbols and tests are used without a visible caller.
- A wrapper or option: cite all its users.

Leave alone: checks on outside input, and structure that a document or decision requires. If you see a definite bug, add
one line under "Out of mode".

Fields:
- Why unnecessary: the proof
- Simpler form: what remains
- Behaviour change: none, or exactly what changes
```

## Check a claim

1. Search the whole repository yourself, including strings, manifests and CI. `blood lint --dead` helps for Blood code.
2. For an impossible state, open the type or check that rules it out, then every caller. One caller that can reach it keeps
   the guard.
3. Check whether a topic document or a coming exit criterion of the current milestone needs it.
4. Include what goes with it: its tests, fixtures and documentation.
5. Reject what is only taste.

## Severity

- **high**: a whole file, package or layer without a purpose, or a dead path that misleads readers.
- **medium**: a function, an option or a block.
- **low**: single lines and comments. Group them by file.

## Report fields

- What: what is there
- Why unnecessary: the proof
- Simpler form: what remains
