---
status: accepted
date: 2026-12-24
decision-makers: owner
---

# ADR-0067: Write no comments in code

## Context and problem

Source code can carry comments: text for the reader that the compiler ignores. They can say what the code does or why it
does it. Tenax also has documents in `docs/` and `README.md` files next to the code. Do we explain code in comments?

## Considered options

* **No comments in code**

No other options were written down.

## Decision

We chose **no comments in code**, tests included. The reason was not written down at the time. The owner added it on 2026-12-24:

Comments always end up lying. The code changes and they stay behind, with old facts and old decisions, and they clutter the code. The
code itself is the truth.

The code has to say what it does with names, types, small functions and test names. A reason that code cannot show goes to
`docs/`. When the rule came, the existing comments were removed and their reasons were moved to the `README.md` files of the
packages.

There are two exceptions:

* Lines that start with `///` and that a program prints, such as the help text of a command.
* Copyright headers of code that was ported from another project.

Configuration files, such as TOML, YAML and Dockerfiles, may have comments.

The rule is in [AGENTS.md](../../AGENTS.md#no-comments-in-code).

### Consequences

* Good, because the reasons that code cannot show are collected in documents.
* Bad, because a reader of the code does not see a reason next to the line that it explains, and has to know where to look
  for it.
* Bad, because code and its reasons are in different files, so a change to the code can leave the document out of date.

## More information

Written down after the fact, in December 2026. The decision first appears in commit `418da26`. The existing comments were
removed in commit `d60cc22`.

Related: [ADR-0005](0005-code-from-cockroachdb.md), whose ported files keep their original header.
