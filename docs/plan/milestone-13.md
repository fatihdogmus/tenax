# Milestone 13: Cost-Based Planner, Statistics & Tier B Regression Climb (v1.0 Compatibility Gate)

[Back to the plan](README.md)

Four parts:

| Part | What it builds | Afterwards |
|---|---|---|
| [13.1](milestone-13.1.md) | Roles, privileges and row-level security | Users can be given exactly the rights they need |
| [13.2](milestone-13.2.md) | The features of Tier B that no other milestone builds | Nothing in Tier B is a missing feature any more |
| [13.3](milestone-13.3.md) | Statistics and planning by cost | Large joins are run in a good order |
| [13.4](milestone-13.4.md) | The climb to all of Tier B | v1.0's compatibility is reached |

**Why roles are here and not with the other security in Milestone 14:** 13.4 needs all of Tier B, and 63 test files use roles or privileges. 13.1 to 13.3 hardly depend on each other. 13.4 comes last.
