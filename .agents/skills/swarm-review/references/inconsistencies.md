# Mode: inconsistencies

Places where the code, its structure and its documents contradict each other. The measure is never taste. It is a written
rule, or the way the rest of the code already does the same job.

## What counts

- Code that breaks a rule in `AGENTS.md`, a topic document or an accepted record in `docs/decisions/`.
- A document, README or comment that describes a command, path, number or behaviour that is no longer true.
- Two documents that disagree.
- A version or checksum that differs between `docs/VERSIONS.md` and the place that uses it.
- The same job done in different ways: errors, naming, file layout, test structure.
- A box ticked in `docs/plan/` that the repository does not support.
- A result, date, commit or progress note in a document. `docs/workflow.md` says what may be written down.

Not: preferences without a rule or pattern behind them, anything the formatter or linter enforces, a deliberate exception
that is explained where it happens, or something the plan schedules for a later milestone.

## Tell reviewers

```text
## What to look for
Contradictions between your slice and (a) the written rules, (b) the way sibling code does the same job, (c) what the
documents say. Read the rules before the code. If your slice is a document, check each command, path, name, number and link
in it against the repository.

A finding needs evidence, or drop it:
- A rule: quote it with its `path:line`.
- A pattern: name the siblings that follow it and how many you checked ("7 of 8").
- A stale document: the line of the document and the line of the code that disagree.

Something planned for a later milestone is not missing. If you see a definite bug, add one line under "Out of mode".

Fields:
- Rule or pattern: with its evidence
- Deviation: what is different here
- Direction: which side should change, and why
```

## Check a claim

1. Open the rule. Does it say that, and does it apply here and at this milestone?
2. Count a claimed pattern across the whole repository. An even split is one finding about two habits, not one per file.
3. Check that Blood, a library or PostgreSQL's file formats do not force the difference.
4. Decide the direction. Code that ignores a rule should change. If nearly all code has moved on, the document should.
   An accepted record never changes this way: make it an open question.
5. The same deviation in twelve places is one finding with twelve locations.

## Severity

- **high**: it misleads or breaks something, such as a documented command that fails, or code against an accepted record.
- **medium**: a real deviation from a written rule.
- **low**: drift between siblings, naming.

## Report fields

- Rule or pattern: with its source or count
- Deviation
- Direction: change the code, or change the document
