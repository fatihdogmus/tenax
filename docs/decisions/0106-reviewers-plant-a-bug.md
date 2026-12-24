---
status: accepted
date: 2026-12-24
decision-makers: owner
amends: ADR-0073 (when code is broken on purpose)
---

# ADR-0106: Whoever reviews a change plants a bug in it, and a test must notice

## Context and problem

Agents write most of Tenax, and its tests. A test that was seen to fail once ([ADR-0066](0066-test-first.md)) can fail, but it may still miss the next
likely mistake. From Milestone 6 on, a tool changes the engine on purpose and looks for changes that no test notices
([ADR-0073](0073-climbing-rules.md)). Until then, nobody asks that question. Who checks the tests in Milestones 1 to 5?

## Considered options

* **The reviewer plants a bug by hand**
* **Build the tool now**
* **Wait for Milestone 6**

## Decision

We chose **planting a bug by hand**, because it costs a minute per change and needs no tool.

Whoever reviews a change of behaviour, and did not write it, picks one likely mistake on the changed lines, builds it in and runs the tests. If no test
fails, a test is missing, and the change is not finished. Then the mistake is taken out again. The list of questions for the reviewer is in the
[`tdd` skill](../../.agents/skills/tdd/SKILL.md).

### Consequences

* Good, because weak tests are noticed while their author still knows the code.
* Good, because the reviewer has to understand the change well enough to break it.
* Bad, because one mistake per change is a sample and proves little. The tool of Milestone 6 stays in the plan.
* Bad, because a planted mistake can be forgotten in the code. The reviewer compares the files afterwards.

### Confirmation

A review names the planted mistake and the test that noticed it.

## More information

* In one team's report from 2026, a test suite that agents had written left a third of the planted mistakes unnoticed.
* Agents pass the tests they can see and fail when features are combined: [SpecBench](https://arxiv.org/pdf/2605.21384), section 3.6.
* Look again in Milestone 6, when the tool exists.
