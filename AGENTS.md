# Tenax agent instructions

`docs/PLAN.md` is the architecture and execution plan. Read the sections your task touches before you
start. Its Section 4 decisions are locked: if one looks wrong, stop and raise it.

## Blood code

- **Before you create, edit or review any `.blood` file (including `package.blood` and
  `workspace.blood`), load the `blood` skill.** Use the skill tool with id `blood`, or read
  `.agents/skills/blood/SKILL.md` if your harness has no skill tool. Do this once per session,
  and in every subagent that touches Blood code.
- Blood is pre-alpha and changes often. Trust the skill, `blood guide <topic>` and
  `blood map --sig '<pattern>'` over what you remember about the language.
- After editing, run `blood test`. Before you finish, run `blood check` and `blood lint`.

## Updating the skill

`.agents/skills/blood/` is copied from `skills/blood/` in https://github.com/anomalyco/blood at tag
`v0.0.22` (MIT, see its `LICENSE`), without the three compiler-repo maintenance scripts. Don't edit
it by hand. When the Blood toolchain version changes, copy the skill again from the matching tag and
update the version here.
