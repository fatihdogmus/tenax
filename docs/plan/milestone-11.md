# Milestone 11: Complex Data Types, GIN Inverted Indexes & ICU Collations

[Back to the plan](README.md)

* Complete the PostgreSQL array types begun in Milestone 5 (table columns, multi-dimensional, slicing, array operators/aggregates), `json` and `jsonb` begun in Milestone 5 (comparison, path queries, containment `@>`, existence `?`, full `jsonb_*` OID family), and add range types, domains, enums, composite types, and `inet` and `cidr`.
* Implement **GIN inverted indexes** ([B-tree indexes first](../choices.md#b-tree-indexes-first)) on FDB for `jsonb`, arrays, and `tsvector`/`tsquery` full-text search, integrated with Milestone 8 online backfill.
* Implement **ICU collations** ([ADR-0028](../decisions/0028-collations.md)): `CREATE COLLATION`, per-column/per-expression `COLLATE`, and ICU sort-key encoding inside the `@budget`-gated order-preserving key codec ([ADR-0012](../decisions/0012-key-encoding.md)).

## To decide with the owner

* Bring the extension `uuid-ossp` forward, for Fineract.

## Exit criteria

* [ ] Tier B test groups for arrays, `json`/`jsonb`, enums, domains, ranges, full-text search, GIN indexes, and ICU collations pass in order-aware mode.
* [ ] Algebraic hash/equality PBT, wire text-vs-binary PBT, and ICU sort-order PBT pass against PostgreSQL 18 across Unicode, `jsonb`, and multi-dimensional array edge cases.
* [ ] Multi-node Blood DST passes for GIN online index backfill under concurrent `jsonb`/array updates and partitions.
* [ ] The tests of Healthchecks and Fineract give the same results as on PostgreSQL 18 ([seven more applications](../choices.md#seven-more-applications)).
