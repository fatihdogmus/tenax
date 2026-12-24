---
status: accepted
date: 2026-12-24
decision-makers: owner
---

# ADR-0056: Keep the repository public and run CI only on GitHub's machines

## Context and problem

*Continuous integration* (CI) runs the checks automatically on every change. The machine that runs them is called a *runner*. It
can be one that GitHub provides, or one that we set up ourselves (*self-hosted*). A public repository also takes *pull requests*,
proposed changes, from strangers. When does the repository become public, and where does CI run?

## Considered options

* **Public from the start, with GitHub's runners only**
* **Publish the repository at v1.0, and run CI on a machine of our own**, which was the first idea
* **A public repository with a runner of our own**

## Decision

We chose **a public repository from the start, and only runners that GitHub provides**. CI runs on them are free for a public repository. A
runner of our own on a public repository would let pull requests from strangers run code on it.

* **A self-hosted runner is never registered on this repository.**
* The plan for hosted runners: the checks on every push, longer runs with random seeds every night, and arm64 before each milestone gate.
* Test suites that are too heavy for hosted runners, such as long fault tests on real clusters and long simulations inside FoundationDB's
  server, are run by hand on the development machine before each milestone gate. The results go into [STATUS.md](../STATUS.md).
* CI keeps a *cache* of what it downloads or builds from pinned sources. It never caches test results, so every run really runs every test.

The details are in [workflow.md](../workflow.md#ci).

### Consequences

* Good, because CI runs cost nothing.
* Good, because code from a stranger never runs on a machine of ours.
* Bad, because unfinished work can be seen by everyone.
* Bad, because the heavy suites do not run automatically. They are run by hand, before milestone gates only.

### Confirmation

The CI workflow, `.github/workflows/ci.yaml`, runs on GitHub's `ubuntu-24.04` runner and says in a comment never to add a self-hosted one.

## More information

Written down after the fact, in December 2026. The decision first appears in commit `f6ac45d`. The rule about the cache first
appears in commit `fe67e11`.

Related: [ADR-0044](0044-platforms.md) on the supported platforms.
