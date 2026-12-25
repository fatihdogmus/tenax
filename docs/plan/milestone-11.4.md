# Milestone 11.4: ICU Collations

[Back to Milestone 11](milestone-11.md)

* Implement **ICU collations** ([ADR-0028](../decisions/0028-collations.md)): `CREATE COLLATION`, per-column/per-expression `COLLATE`, and ICU sort-key encoding inside the `@budget`-gated order-preserving key codec ([ADR-0012](../decisions/0012-key-encoding.md)).
* **Collations that treat different texts as equal** (`deterministic = false`), which change what `=`, `UNIQUE`, `DISTINCT` and grouping mean.
* **The version of a collation** is stored with it, because a new version of the rules can change the order of an existing index. A server that has other rules than the index must not read it as if nothing had happened.
* **Which rules:** only [three packages](../decisions/0042-three-ffi-packages.md) may call C, and the ICU library is not one of them.

## To decide with the owner

* Whether Tenax implements the collation algorithm in Blood from Unicode's data, or a fourth package may call the ICU library. The second changes ADR-0042.

## Exit criteria

* [ ] In the Tier B test files about collations, every statement passes in order-aware mode that needs only features built by now. Each exception is listed with its reason.
* [ ] ICU sort-order PBT passes against PostgreSQL 18 across Unicode, for comparison and for the order of keys.
* [ ] An index that was built with another version of a collation is noticed, and never gives wrong rows.
