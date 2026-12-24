---
name: swarm-review
description: Sweep the Tenax codebase with many cheap read-only reviewers, one per slice of the code, then check every claim and report only what holds. Five modes - bugs (defects, wrong PostgreSQL behaviour, tests that cannot fail), inconsistencies (code against the documents, locked decisions or its own siblings), slop (dead or needless code), refactor (duplication, tangled structure) and performance (FoundationDB round trips, transaction limits, waiting threads, memory, slow algorithms). Use it when the user asks for a swarm review, a bug hunt, a codebase-wide audit, a cleanup pass, or a search for inconsistencies, refactor candidates or slow code across the repository or a package. Not for reviewing one change; the subagent skill covers that.
---

# Swarm review

Many cheap reviewers each read one slice of the code in full and report candidates. Their reports are leads, not
findings: reviewers overstate, misread contracts and invent line numbers. The value comes from checking every claim
against the code. Ten verified findings are worth more than a hundred unchecked ones.

A run only reads and reports. It changes no code and commits nothing.

## Who does what

Load the `subagent` skill first. Its rules on usage, worktrees, briefs, commands and verification apply; this skill adds
only what is specific to a swarm.

- The **main session** agrees mode and scope with the user and briefs one orchestrator to follow this skill.
- The **orchestrator** slices, launches the reviewers, verifies every claim itself and writes the report.
- The **reviewers** are `worker-deepseek`, one per slice, read-only.

## Inputs

- **Mode** (required): one per run, because a reviewer with one question reads deeper. For several modes, do one run after
  another. If the user names none, ask.

  | Mode | Question | Reference |
  |---|---|---|
  | `bugs` | What does the wrong thing for input that can really happen? | [bugs.md](references/bugs.md) |
  | `inconsistencies` | What contradicts a document, a locked decision or its siblings? | [inconsistencies.md](references/inconsistencies.md) |
  | `slop` | What can be deleted without changing behaviour? | [slop.md](references/slop.md) |
  | `refactor` | What is needed but badly shaped? | [refactor.md](references/refactor.md) |
  | `performance` | What costs more than the work needs, or hits a hard limit? | [performance.md](references/performance.md) |

- **Scope** (optional): paths to review. The default is all code written for Tenax.

## Step 1: Prepare the run

1. Read the reference of the mode. It says what counts, what to tell reviewers and how to check a claim.
2. Choose a run directory outside the repository, in the session's temporary folder: `swarm-review/<mode>/`. If it already
   holds a `progress.md`, continue that run.
3. Review committed code. If the main tree has uncommitted work, ask whether to include it, and note the answer in the
   report.
4. List the files with their line counts. This compares the commit with Git's empty tree, so the first number is the
   length of each file:

   ```sh
   git diff --numstat "$(git hash-object -t tree /dev/null)" HEAD -- . ':!third_party' ':!.agents/skills/blood' ':!*.lock' ':!*.svg' ':!testkit/selftest/expected' ':!docs/audit/regression-features.md'
   ```

   Vendored, generated and deliberately wrong files are left out. For `inconsistencies` keep the documents in; for the
   other modes review code, scripts, containers and CI only.
5. Cut the list into slices of about 1,500 lines, small enough to read in full:
   - Keep a file with its tests, and a package together where it fits. A larger file is a slice of its own.
   - Every file belongs to exactly one slice.
   - Number the slices `01`, `02` and so on. Do not invent slices to reach a number: a small codebase is a small swarm.
6. Write `progress.md` with one row per slice: id, paths, lines, state (`pending`, `running`, `verified`, `failed`),
   session, worktree, confirmed findings.

## Step 2: Launch reviewers in waves

1. Create and prepare one worktree per slice, plus one named `verify` for your own reading and tests. They pin the state
   under review, so line numbers stay valid while the main tree moves on.
2. Launch at most ten reviewers at a time, each with the brief below. Record the sessions in `progress.md`.
3. Verify each report when it arrives (Step 3). Start the next wave only when the current one is verified; otherwise
   unchecked claims pile up.
4. After each wave, confirm that every worktree is unchanged, then reset and remove it.

If a reviewer fails, resume its session once. If it fails again or read little, split its slice and start two new
reviewers. Record a slice that never got a usable report as `failed`, and list it under "Not covered".

### Reviewer brief

Fill in the placeholders and paste the "Tell reviewers" block of the mode.

```text
## Objective
Read-only review of one slice of Tenax, a PostgreSQL-compatible SQL engine on FoundationDB, written in Blood.
Mode: <mode>. You report candidates. The orchestrator opens every line you cite and discards what does not hold.

## Working directory
Work only in <worktree>. Use absolute paths inside it, and set the shell's working directory to it.
Never read from or write to <main-tree>.

## Your slice
You own exactly these paths. Others own the rest:
- <path>
Read other code whenever you need it to trace a caller or a contract, but report only what is located in your slice.

## Read-only
Do not edit, create, move or delete files. Do not run builds, tests, linters, formatters or the server.

## How to work
1. Read AGENTS.md, then the documents its table names for the area of your slice.
2. If the slice has Blood code, load the `blood` skill. Blood is new: check how the language or `std` behaves in the skill,
   `blood guide <topic>` or the Blood source before you claim something about it. Do not guess from other languages.
3. Read every file of the slice in full, production code before tests.
4. Trace a candidate before reporting it: open the callers, callees, types, documents and tests that decide it. Drop it if
   it does not survive.
5. Depth beats breadth. If you run out of room, stop and say exactly what you did not read.

<"Tell reviewers" block of the mode>

## Report
For each finding:

### F<n>: <one sentence that states it>
- Location: `path:line`, inside your slice
- Code: the lines, quoted exactly
<fields of the mode>
- Traced: the `path:line` references you opened to check it
- Severity: high | medium | low. Confidence: high | medium | low

Then two lists:
### Files read in full
### Not covered
Every file of the slice you did not read in full.

No praise, no summary, nothing a formatter or linter reports. If you found nothing, say so and still give both lists.
```

## Step 3: Verify every claim

The orchestrator does this itself. A second cheap model agreeing with the first is not evidence.

1. Open the cited line in `verify`. If the quoted code is not there, reject the claim.
2. Follow "Check a claim" in the reference of the mode.
3. Decide:
   - **Confirmed**: it holds. Set the severity yourself; reviewers inflate it.
   - **Rejected**: it is wrong. Record why, so nobody examines it again.
   - **Open question**: it depends on something neither the code nor the documents settle. Phrase the question for the
     owner. If the claim is that a locked decision (D1 to D18) is wrong, it always goes here.
4. Note how each confirmed finding was checked: **read** (the code, its callers and the rules were read) or **test** (also
   reproduced, with the command and its output). Prefer a test when it is cheap and settles the matter.
5. Merge reports of the same problem into one finding with all its locations.
6. Copy what the reviewer did not read into "Not covered". Otherwise an unread area looks clean.

A slice without confirmed findings is a valid result. A bug in Blood itself is not a Tenax finding: write a minimal
reproducer and list it separately.

## Step 4: Report

Write `report.md` in the run directory:

```markdown
# Swarm review: <mode>

Commit `<sha>`, scope <scope>, <n> slices, <date>.

## Summary
Totals by severity and by how they were checked, the findings that matter most, failed slices.

## Findings
### B03-1 (high, test): <one sentence that states it>
- Where: `path:line`
<report fields of the mode>

## Open questions
## Rejected claims
## Blood reproducers
## Not covered
```

- An id is the first letter of the mode, the slice and a running number. Ids never change once written.
- Count the totals from the finished file, not from memory.
- Remove the remaining worktrees. Keep any reproduction test as a diff in the run directory.
- Give the main session the path of the report, the totals, the findings that matter most, the open questions, and what was
  not covered. "No findings" in an unread area is not a clean result.

The report stays out of the repository. Fixing findings is a separate task that starts when the user picks them. Each fixed
bug then gets a regression test that failed before the fix.
