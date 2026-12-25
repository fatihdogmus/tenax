# Milestone 11: Complex Data Types, GIN Inverted Indexes & ICU Collations

[Back to the plan](README.md)

Four parts:

| Part | What it builds | Afterwards |
|---|---|---|
| [11.1](milestone-11.1.md) | All of arrays, and enums, domains, composite types, ranges and network addresses | Columns can hold more than single values |
| [11.2](milestone-11.2.md) | All of JSON | Queries can look into JSON, and two more applications run |
| [11.3](milestone-11.3.md) | Full-text search and GIN indexes | Searches inside texts, arrays and JSON are fast |
| [11.4](milestone-11.4.md) | ICU collations | Text sorts by the rules of a language |

All four can [begin together](README.md#what-can-run-at-the-same-time). Two things wait: JSON functions that return arrays and rows need 11.1, and GIN indexes, which are over arrays, JSON and texts, need 11.1, 11.2 and Milestone 8.
