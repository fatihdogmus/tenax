---
status: accepted
date: 2026-12-24
decision-makers: owner
---

# ADR-0087: CI fails if a test is switched off

## Context and problem

Blood can leave a test out with `@skip`, or with `@target` on some platforms. `blood test` still succeeds then, even if every
test is skipped. Agents write most of Tenax, and switching off a failing test is the easiest way to a green run. How do we
make sure that all tests really ran?

## Considered options

* **CI refuses every test that is left out**
* **Rely on review**

## Decision

We chose that **CI refuses it**, because a rule that a machine checks cannot be forgotten. CI lists all tests with
`blood --json test --list` and fails if one is left out, or if there are none. Switching one off needs the owner.

### Consequences

* Good, because a green run means that every test ran.
* Bad, because a test for one platform only is not possible without changing this rule. arm64 may need that later.
* Bad, because it does not notice a test that was deleted, or one that checks nothing. Review has to.

### Confirmation

With a test marked `@target` for another platform, the check failed and named the test.

## More information

The rule is part of the [CI gate](../workflow.md#ci).

Related: [ADR-0066](0066-test-first.md) on writing the test first, [ADR-0073](0073-climbing-rules.md) on measurements that cannot
be faked.
