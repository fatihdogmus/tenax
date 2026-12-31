---
status: accepted
date: 2026-12-24
decision-makers: owner
amends: ADR-0037 (what a replay token holds)
---

# ADR-0063: In simulation, the tape decides in which order things happen

## Context and problem

A simulation runs several SQL nodes against a simulated store. All its random choices should come from the *tape*, a recorded list of numbers.
A failure is then repeated from the tape, and *shrunk*: numbers are removed or made smaller while the failure stays. [ADR-0037](0037-generated-input-and-simulation.md)
promises this for every failure. But one choice is not on the tape in Blood 0.0.22: which waiting task goes on next. Blood draws it from a private
generator. So a failure that depends on the order may not even happen again when its token is replayed, and shrinking cannot simplify the order.
The order is the heart of a bug between nodes. How does it get onto the tape?

## Decision drivers

* A failure shrinks to a short story: few transactions, and few places where the order is unusual.
* No change to Blood, and no switch in the server.
* The simplest thing that works in Milestone 2.

## Considered options

* **Delays from the tape** for every operation of the simulated store and network
* **A controller** that holds all pending operations and picks the next one
* **Leave the order to Blood's seed**

## Decision

We chose **delays from the tape**, because simulated time then decides the order, and Blood already handles simulated time.

Each operation of `SimKvStore` and each message of `SimNet` waits for a simulated time drawn from the tape. Zero means the ordinary order, so
shrinking moves towards it. No two nodes may wake at the same moment, because the private generator would then decide again. So the number of the
node is added to every wait. Every trial also sets Blood's generator from the tape as its first step, for the choices that remain inside a node.

The details are in [testing.md](../testing.md#simulation-generated-input-and-model-checking).

### Consequences

* Good, because shrinking and replaying cover the order between nodes, which they do not today.
* Good, because time limits, pauses and slow operations are the same mechanism: a long delay.
* Good, because Blood's `--fuzz`, which changes recorded numbers, can then also change the order.
* Bad, because tasks inside one node are still ordered by the generator between two operations. Code that shares memory inside a node needs its
  own waiting points, such as locks and the reload of the catalog cache.
* Bad, because each operation costs one more number on the tape and one more switch of tasks. The cost in the interpreter is not measured.

### Confirmation

* Milestone 2 plants a bug that needs one certain order of two commits. The shrunk failure has two transactions and at most a few delays that
  are not zero, and its token repeats it.
* A test runs the same tape twice, in a fresh process and after a hundred other trials, and gets the same list of events.

## Pros and cons of the options

### A controller

* Good, because every step is one clear choice, and methods that favour some tasks are easy to add.
* Bad, because it must also decide when every timer fires, and it hangs if a task waits for something it does not know.
* It can replace the delays later without changing the tests.

### Leave the order to Blood's seed

* Good, because there is nothing to build.
* Bad, because a failure between nodes stays as large as it was found, and small changes to the code change what an old token does.

## More information

* **The gap is real.** With Blood 0.0.22, `verify.simulate` found a failure that needs one order of three tasks, and all 20 replays of its token
  passed. We reported it: [anomalyco/blood#4429](https://github.com/anomalyco/blood/issues/4429). In the source, the next task comes from a private
  generator (`compiler/eval/vm_fibers.blood`, lines 1348 to 1352 and 1647 to 1659), which `verify.simulate` never sets
  (`pkg/verify/run.blood`, lines 291 to 295).
* **Added on 2026-12-31:** Blood 0.0.28 repairs this for `verify.simulate`, whose tokens now repeat the order. `verify.property`, which our simulations use,
  still does not set the generator, and in neither can shrinking make the order simpler. So the decision holds, and so does the seed from the tape.
* **The repair works in a small test** with three tasks that each wait three times: 99 tapes gave the same order under nine other seeds each, and a
  planted bug shrank to at most three delays that were not zero. A first version numbered the waits in the order they began. It failed, because that
  order comes from the private generator too. Hence the number of the node.
* What is scheduled matters more than how cleverly: in a benchmark with threads, a random choice found 29.75 instead of 20.85 bugs on average when
  it chose only among the interesting events ([SURW, ASPLOS 2025](https://zhaohuanqdcn.github.io/assets/files/asplos25.pdf), table 1).
* For messages between machines, a random order was as good as or better than a cleverer method on five of six programs with bugs
  ([PCTCP, OOPSLA 2018](https://doi.org/10.1145/3276530), table 3). None of these studies tested a database.
* Look again if Blood puts its scheduler on the tape, or if Milestone 2 measures that the delays cost too much.
