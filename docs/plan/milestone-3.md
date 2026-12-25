# Milestone 3: Core SQL, Transactions, Algebraic PBT & `COPY`

[Back to the plan](README.md)

From here on, users can store their own data. Four parts. After 3.1, the others [run beside each other](README.md#what-can-run-at-the-same-time):

| Part | What it builds | Afterwards |
|---|---|---|
| [3.1](milestone-3.1.md) | One table: create, write, read, change, delete | `CREATE TABLE`, `INSERT` and `SELECT ... WHERE id = 1` work from `psql`, each statement on its own |
| [3.2](milestone-3.2.md) | Transactions through SQL | `BEGIN`, `COMMIT`, savepoints and `FOR UPDATE` work, and conflicts are judged by PostgreSQL |
| [3.3](milestone-3.3.md) | All types and functions of Phase 1, and the measurements | Dates, `numeric` and the rest work, and every run says what to fix next |
| [3.4](milestone-3.4.md) | `COPY`, temporary tables, `ALTER TABLE`, `test_setup` | PostgreSQL's own test suite can prepare its tables on Tenax |

If there are not enough lanes, transactions come before the many types, because most drivers send `BEGIN` by themselves, and because a mistake there is the most expensive one to find late.

## To decide with the owner

* **Before 3.1:** how advisory locks work, and what `LOCK TABLE` and `lock_timeout` do ([ADR-0074](../decisions/0074-advisory-locks-lock.md)). They are built in [Milestone 5.5](milestone-5.5.md).
