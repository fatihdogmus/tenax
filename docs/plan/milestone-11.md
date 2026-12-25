# Milestone 11: Complex Data Types, GIN Inverted Indexes & ICU Collations

[Back to the plan](README.md)

Four parts:

| Part | What it builds | Afterwards |
|---|---|---|
| [11.1](milestone-11.1.md) | All of arrays, and enums, domains, composite types, ranges and network addresses | Columns can hold more than single values |
| [11.2](milestone-11.2.md) | All of JSON | Queries can look into JSON, and two more applications run |
| [11.3](milestone-11.3.md) | Full-text search and GIN indexes | Searches inside texts, arrays and JSON are fast |
| [11.4](milestone-11.4.md) | ICU collations | Text sorts by the rules of a language |

11.1 to 11.3 follow each other: JSON functions return arrays and rows, and a GIN index is an index over arrays, JSON and texts. 11.4 needs none of them and can run beside them.
