---
status: accepted
date: 2026-12-24
decision-makers: owner
---

# ADR-0085: Write every major decision down as a record

## Context and problem

The main decisions of Tenax had [numbers](README.md#the-old-numbers-d1-to-d18), first inside the plan and later in the
documents about each topic. Other choices were short notes in `docs/decisions/`. One number often held several
decisions, and a decision that was replaced disappeared from the text. So a later reader could not see what had been tried
before. How do we keep decisions and their reasons?

## Considered options

* **One record for each decision, in the MADR format**

No other options were written down.

## Decision

We chose **one record for each major decision**, because records of decisions that no longer hold stay too. They tell the next
reader what was tried, so that nobody repeats it or undoes a choice without knowing its reason.

The format is *MADR*, a widely used form of the *architecture decision record* (ADR): a short file that says what was chosen,
what else was possible, why, and what it costs.

* A record does not change once it is accepted. A new record replaces it, as a whole or in part.
* The topic documents say how Tenax works today. Records hold the decision and its reason at the time it was made.
* Only the owner accepts, rejects or replaces a decision.

The rules and the index are in [README.md](README.md), and new records start from the [template](template.md).

### Consequences

* Good, because each decision has its own reason and costs in one place.
* Good, because replaced and rejected ideas remain readable.
* Bad, because there are many more files.
* Bad, because the records are a second place to keep in step with the topic documents. A document that contradicts an
  accepted record is a mistake to fix.
* Bad, because a record written after the fact cannot give a reason that was not written down at the time, and has to say so.

## More information

Written down after the fact, in December 2026. The decision first appears in commit `5bb9492`.

Old commits and the files in [`evidence/`](evidence/) still use the old numbers. The table in
[README.md](README.md#the-old-numbers-d1-to-d18) leads from each number to its records.
