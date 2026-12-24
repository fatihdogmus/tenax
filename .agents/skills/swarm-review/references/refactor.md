# Mode: refactor

Code that is needed but could have a better shape with exactly the same behaviour. A finding is a proposal: concrete enough
to act on, and honest about what could break.

## What counts

- The same logic in three or more places, or in two large ones.
- A function or file that does several jobs and cannot be read in parts.
- Deep nesting, flags that switch between unrelated behaviours, the same condition tested again and again.
- Logic in the wrong package, or a package that knows another one's internals.
- Hand-written code for something `std`, a Blood package or an existing helper already does.
- States that a type could rule out: loose flags and optional fields where an enum fits, or a handle that should be
  `linear`.
- Names that say something else than the code does.

Not: formatting, taste, abstractions for use that does not exist yet, code that can simply go (`slop`), or changes to the
wire protocol, the stored key and row format, or a locked decision.

## Tell reviewers

```text
## What to look for
Code in your slice that is needed but could have a better shape with identical behaviour. Read docs/architecture.md first:
a proposal must respect the packages and keep C calls isolated.
- Give every location with its line range. For duplication, search outside your slice too.
- List each difference between the copies, or say that you compared them line by line and found none. The differences are
  where a refactor breaks things.
- Propose a concrete shape: where it lives, its name and signature, or how it splits. "Extract a helper" is not enough.
- Name the tests that cover the code today.
If you see a definite bug, add one line under "Out of mode".

Fields:
- Problem: what is repeated or tangled, with numbers
- Differences: between the copies
- Proposed shape
- Covered by: tests
- Risk: what could change behaviour
```

## Check a claim

1. Compare the copies yourself. A small difference is often the reason they are separate.
2. Search for more copies. The best findings span several slices; merge them.
3. Check that a helper or package that is said to exist really does and really fits, including its edge cases.
4. Check the proposal against `docs/architecture.md`, the locked decisions and what Blood allows. Closures, for example,
   cannot be stored.
5. Check which tests would catch a mistake. If there are none, the first step of the proposal is to write them.
6. Reject abstractions over two small uses, and renames of taste.

## Severity

- **high**: copies that have already drifted apart, or a tangle in code that guards data.
- **medium**: duplication or tangling inside one package.
- **low**: local simplifications and names.

## Report fields

- Problem: with numbers
- Proposed shape
- Differences and risk: including which tests cover it
- Size: one file, one package, or several packages
