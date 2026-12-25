# Milestone 12: Procedural SQL, Triggers, Analytics & Partitioning

[Back to the plan](README.md)

Four parts:

| Part | What it builds | Afterwards |
|---|---|---|
| [12.1](milestone-12.1.md) | SQL functions, `PL/pgSQL`, cursors | Programs can run inside the database |
| [12.2](milestone-12.2.md) | Triggers, rules, generated columns, `MERGE`, views that can be changed | The database reacts to changes by itself |
| [12.3](milestone-12.3.md) | Window functions and grouping sets | Running totals, rankings and reports |
| [12.4](milestone-12.4.md) | Inheritance and partitioning | Large tables can be cut into parts, and three more applications run |

All four can [begin together](README.md#what-can-run-at-the-same-time). Two things wait: triggers need the functions of 12.1, and partitions need the triggers of 12.2 and Milestone 8.
