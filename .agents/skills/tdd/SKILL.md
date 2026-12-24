---
name: tdd
description: Test-first workflow for Tenax. Start with a failing test at the outside (a PostgreSQL statement, a wire message, a simulated cluster or a command), then build inwards with small properties until it passes. Use it whenever you add or change behaviour, or fix a bug, in Blood or C code of this repository. Not needed for pure refactors, renames, documents or configuration.
---

# Test-driven development

Write the test that fails, then the code that makes it pass. A test you never saw fail proves nothing: it may be checking
the wrong thing, or nothing at all.

Read `docs/testing.md` first. It says what must be tested and how; this skill gives the order of work. For the language side,
load the `blood` skill and run `blood guide testing`.

## Two loops

```
OUTER LOOP   one failing test at the edge of the system: what the user or client sees
  |
  +-- INNER LOOP   red -> green -> refactor, once per rule
  |     a property or model check inside one package
  |
  the outer test passes: the feature is wired together
```

The outer test keeps you honest about the goal. The inner tests find mistakes close to where they are, and cover the many
cases the outer test does not.

## Where to start

| Change | Outer test | Inner tests |
|---|---|---|
| SQL feature | The statements in the smallest regression file that needs it, run with `testkit` | Properties of the type, function or operator |
| Type, codec or encoding | None needed | Round trip, order, equal values hash the same, same text and binary form as PostgreSQL |
| Wire protocol | A real client session | Messages split at any byte, model check of the session states |
| Transactions, DDL, sequences, background work | A simulated cluster with faults, checked for lost or doubled writes | Model check of the protocol, comparison with a simple in-memory reference |
| Planner rule or operator | The query against PostgreSQL | Same result with and without the rule |
| FoundationDB client | The same random operations on the real cluster and the simulated store | Properties of each message or limit |
| Command or test tool | The command's output and exit status | Properties of the parts that parse or compare |
| Bug | The smallest input that shows it, wherever it shows | A property that covers the whole class of the bug |

If no outer test can run yet because a lower layer is missing, build that layer first with inner tests. Do not fake it.

## Steps

### 1. List the behaviours

Before writing code, list what must hold: the normal case, NULL and other special values, limits, errors, and what happens
when each step fails halfway. For SQL behaviour, ask the pinned PostgreSQL container, never your memory: run the statement
and note the result, message, detail, hint and SQLSTATE.

Name the likely mistakes too, and choose input on which they give another answer.

Turn each item into the most general rule you can state. "Encoding 1 gives these bytes" is an example. "Encoded values sort
like the values" is a rule, and it finds cases nobody thinks of. Keep an example where the exact value matters, such as an
error message or a stored format.

### 2. Red

Write one test and run only that one, with `-k` and part of its name. Read the output:

- It must fail **for the reason you expect**. A missing function is a fine first failure, but not the last: add the
  signature with a wrong result, and see the check itself fail.
- *Refused* (exit status 2) is not red. The test did not run.
- If it passes at once, either the behaviour already exists or the test cannot fail. Find out which before going on.
- If the test contradicts PostgreSQL or a document, stop and report it. Do not bend either one.

`verify.property` draws numbers evenly, so 0, the limits and two equal values almost never appear. Draw a *kind* first
(0 = the simplest), then the value. Build valid input instead of throwing invalid input away: rejected cases are not replaced.

### 3. Green

Write the least code that passes, without special cases for the test. Run the test again, then its neighbours. If a property
fails, it prints the smallest failing input and a `bt1_` token. Put the token in the test's `regress:` list, so that this case
is tried on every run from then on.

### 4. Refactor

With everything green, improve names, remove duplication and move logic to the package it belongs to. Behaviour and tests
stay the same. Then take the next item of the list.

### 5. Close the outer loop

Run the outer test. If the inner tests pass and it does not, the pieces are wired together wrongly: fix that, and ask whether
an inner test was missing. Then break the most important line you wrote and check that a test fails. Restore it, and run
`blood test`, `blood check` and `blood lint`.

## Example

The rule: encoded integers sort like the integers. The code is the obvious attempt, and it is wrong for negative numbers.

```blood
pub fn encode(value: i32) -> Vec<u8> {
    let out = std.bytes.Bytes.new()
    out.push_u32_be(value.cast_unsigned())
    std.bytes.Bytes.into_vec(move out)
}

test "encoded integers sort like the integers" {
    verify.property(trials: 200) { mut t =>
        let a = t.draw<i32>()
        let b = t.draw<i32>()
        (a < b) == (encode(a) < encode(b))
    }
}
```

Red, with the smallest failing input and its token:

```text
property failed at trial 4 of 200: draws [1, 0, 0, 0]
replay token: bt1_8_property_6402547591711310987_1_0_0_0
```

Keep the case, then fix the code by flipping the sign bit:

```blood
verify.property(trials: 200, regress: ["bt1_8_property_6402547591711310987_1_0_0_0"]) { mut t =>
```

```blood
out.push_u32_be(value.cast_unsigned() ^ 0x80000000)
```

The function goes in the package and the test in its `*_tests.blood` file. `verify` is a test dependency:
`test_deps: [Dep { name: "verify", source: .Blood }]`. Run `blood pkg lock` after adding it.

## Fixing a bug

1. Reproduce it with the smallest input, in a test that fails.
2. Ask which rule it breaks, and why no test caught that. Write or widen the property, and see it fail too.
3. Fix the cause, not the case.
4. Keep the reproducer: a `bt1_` token in `regress:`, or a named example if there is no token.

## Tests that cannot fail

Watch for these in your own work and in reviews:

- A `verify` function that only returns a verdict, such as `verify.check` or anything starting with `try_`, whose verdict
  nobody asserts.
- A property that throws away most of its inputs, or whose inputs rarely hit the interesting case. Two random 64-bit keys are
  almost never equal; draw from a small range when equality matters.
- An expected value computed by the code under test.
- A reference model that copies the logic, and so the mistake.
- A simulation in which no fault ever happened. Count the faults and conflicts, and assert that there were some.
- An error test that accepts any error. Check the SQLSTATE and the message.
- A loop over cases that may be empty.

Never edit PostgreSQL's expected files, weaken a check or raise a limit to get to green.

## Reviewing tests that somebody else wrote

1. Where does the expected value come from? Could it be wrong in the same way as the code?
2. Plant one likely bug yourself, on the changed lines. Does a test fail? If not, one is missing. Take the bug out again, and
   compare the files afterwards. Name the bug and the test in the review.
3. Would swapped, reversed or off-by-one code give another answer on the inputs that are drawn?
4. How often does the input reach the interesting place, and does the test check that?
5. What does the generator leave out, and was that added after a failure?
6. Does the test look at the result, or only that nothing crashed?
7. Does one test combine this feature with those that share its state?

## When the author cannot run tests

If work is split between agents and only one of them runs tests, the author still writes the test first and reports, for each
test, how it should fail and which line of code makes it pass. Whoever runs the tests confirms both: red without that line,
green with it.

## Done when

- Every behaviour on the list has a test that was seen to fail for the right reason.
- General rules are properties, and concurrent or stateful behaviour runs in simulation.
- The outer test passes.
- `blood test`, `blood check` and `blood lint` pass.
