---
status: accepted
date: 2026-12-24
decision-makers: owner
amends: ADR-0037 (how a model is compared with the code)
---

# ADR-0070: The session is one plain function, and PostgreSQL judges its model

## Context and problem

A session decides what each protocol message means at each moment: whether a statement may run, whether the transaction has failed, what is skipped
until the next `Sync`. Milestone 1 proves these rules with a small model in `pkg/verify`. But a proof says only that the code agrees with the model.
If one agent writes both, both can contain the same mistake. And if the rules are spread over code that also reads sockets and calls the
storage, the proof covers a copy of them and not the code itself. How is the session built, so that its rules can really be checked?

## Decision drivers

* The checked code is the code that runs.
* Something that knows PostgreSQL's behaviour judges the model.
* It must be decided before Milestone 1, because it is how the code is cut.

## Considered options

* **One plain function, and PostgreSQL judges the model**
* **Rules inside the connection code,** and a separate model of them
* **Example conversations only,** without a model

## Decision

We chose **one plain function**: it takes the state of the session and one message or event, and returns the new state and what to do. It has no
sockets, no storage and no clock.

* `pkg/verify` checks this function itself against the model, in every state.
* Every step of the model also becomes a script of messages. PostgreSQL 18, the model and Tenax must give the same answers.

The details are in [testing.md](../testing.md#simulation-generated-input-and-model-checking).

### Consequences

* Good, because the proof is about the real code, and the model is not judged by its author.
* Good, because the function can be tested with millions of steps, without a network.
* Bad, because the code around it must translate every step into real work and report back.
* Bad, because rows, `COPY` and cancels do not fit into single steps and need tests of their own.

### Confirmation

Milestone 1 ends only when every step of the model exists as a script on which all three agree, and the check fails for a rule that is wrong in both
the code and the model.

## More information

* MongoDB generated 4,913 tests from a small model. They reached every branch of the code, and handwritten tests reached 21%
  ([VLDB 2020](http://www.vldb.org/pvldb/vol13/p1346-davis.pdf), section 5.2). In the same paper, comparing a finished system with a model written
  afterwards was given up.
* No source lets a third program judge the model. That part is our own idea.
* Look again if the scripts turn out to need so many exceptions that they no longer judge anything.
