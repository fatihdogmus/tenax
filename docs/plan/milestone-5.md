# Milestone 5: Relational Breadth & Metamorphic Planner PBT

[Back to the plan](README.md)

Everything that makes Tenax a relational database and not only a set of tables. Six parts, one after the other:

| Part | What it builds | Afterwards |
|---|---|---|
| [5.1](milestone-5.1.md) | Indexes, `UNIQUE`, `ON CONFLICT` | Searches by other columns are fast, and a data checker guards every index |
| [5.2](milestone-5.2.md) | Joins, grouping, subqueries, `WITH` | Queries over several tables |
| [5.3](milestone-5.3.md) | `CHECK` and foreign keys, also deferred ones | The database refuses data that does not fit together, on every server at once |
| [5.4](milestone-5.4.md) | Sequences, views, prepared statements that follow schema changes | `SERIAL` and `IDENTITY` columns, `CREATE VIEW` |
| [5.5](milestone-5.5.md) | What real applications need: some of arrays, stored JSON, driver metadata, advisory locks | JDBC, `\d` and ORMs find their way around |
| [5.6](milestone-5.6.md) | Everything together: recorded applications and the main benchmarks | It is known which statements of five real applications still fail |

* **Indexes come first,** because foreign keys and most joins are only usable with them.
* **Queries come before constraints,** because the generated tests of constraints change data through `WITH`, `UPDATE ... FROM` and subqueries.
* **The core files** of PostgreSQL's suite each touch several parts. So a part counts only the statements that need nothing later, and 5.6 counts them all.
* **[Borrowed scenarios](../testing.md#borrowed-scenarios) and isolation specs** are adopted in the first part that has what they need. The parts name the ones they expect.
