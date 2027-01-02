# Milestone 11.1: Arrays, Ranges & Types Made by Users

[Back to Milestone 11](milestone-11.md)

* **Arrays,** begun in Milestones [5.5](milestone-5.5.md) and [5.6](milestone-5.6.md): table columns, multi-dimensional arrays, slicing, changing single elements, array operators and aggregates, `unnest`, and `VARIADIC`. Also what `int2vector` and `oidvector` still lack: table columns, arrays of them, their order, casts from a computed text, and `UNION`, `INTERSECT`, `EXCEPT` and `PARTITION BY` over `oidvector`.
* **Types made by users:** enums (also adding a value later), domains with their constraints, and composite types, with rows as values and tables as types.
* **Range and multirange types,** built in and made with `CREATE TYPE ... AS RANGE`.
* **Network addresses:** `inet` and `cidr`, which Healthchecks needs, and `macaddr` and `macaddr8`.
* **Polymorphic functions** (`anyarray`, `anyenum`, `anyrange` and the like), which all of these rely on.
* All of them work as columns of keys and indexes where PostgreSQL allows it, with [example bytes](../storage.md#changing-a-stored-format) of each new form.
* **Tests to adopt:** CockroachDB's `check_constraints`, its regression tests for #46675 with `(k, a) IS NULL` and `IS NOT NULL`, when rows as values are built.

## Exit criteria

* [ ] In the Tier B test files about arrays, enums, domains, composite types, ranges and network addresses, every statement passes in order-aware mode that needs only features built by now. Each exception is listed with its reason.
* [ ] Algebraic hash/equality PBT and wire text-vs-binary PBT pass against PostgreSQL 18 for all these types, also for multi-dimensional arrays, empty ranges and `NULL` inside of values.
* [ ] Key-codec order PBT passes for each of these types that can be part of a key.
* [ ] tokio-postgres reads types that are not built into the driver, in the [driver programs](../../testkit/README.md#real-drivers).
