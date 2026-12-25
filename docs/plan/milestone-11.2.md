# Milestone 11.2: JSON

[Back to Milestone 11](milestone-11.md)

`json` and `jsonb` can be stored since [Milestone 5.5](milestone-5.5.md). Now queries can compute with them.

* **Operators and functions:** reading parts, containment `@>`, existence `?`, comparison, changing and building values, and the full `jsonb_*` OID family. `SELECT DISTINCT` on a `jsonb` column stops being an error.
* **Path queries** (`jsonpath`) with their own small language and its errors.
* **SQL/JSON:** `JSON_VALUE`, `JSON_QUERY`, `JSON_EXISTS`, `JSON_TABLE` and the constructors.
* **The stored form of `jsonb`** was [chosen before its operators existed](../choices.md#stored-json-in-phase-1). Measure whether reading one key out of a large value is fast enough, and change the form, with a new version, if it is not.

## To decide with the owner

* Bring the extension `uuid-ossp` forward, for Fineract.

## Exit criteria

* [ ] In the Tier B test files about JSON, every statement passes in order-aware mode that needs only features built by now. Each exception is listed with its reason.
* [ ] Algebraic hash/equality PBT and wire text-vs-binary PBT pass against PostgreSQL 18 for `jsonb`. Generated path queries over generated values give the same result or error.
* [ ] The tests of Healthchecks and Fineract give the same results as on PostgreSQL 18 ([seven more applications](../choices.md#seven-more-applications)).
