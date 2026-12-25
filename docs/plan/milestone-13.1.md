# Milestone 13.1: Roles, Privileges & Row-Level Security

[Back to Milestone 13](milestone-13.md)

* **Roles in the catalog of the cluster:** `CREATE`, `ALTER` and `DROP ROLE`, membership, passwords, and settings per role and database. The [file of users](../server.md#the-file-of-users) then only makes the first login possible, or goes away.
* **Privileges:** `GRANT` and `REVOKE` on every kind of object, default privileges, ownership, `REASSIGN OWNED` and `DROP OWNED`, and the functions that ask about them (`has_table_privilege` and the like).
* **`SET ROLE`, `SET SESSION AUTHORIZATION`** and functions with `SECURITY DEFINER`.
* **Row-Level Security:** `CREATE POLICY` and `ENABLE ROW LEVEL SECURITY`. A condition of the user must never see a row that a policy hides, not even through an error message, so it runs after the policy unless it is [marked as safe](../execution.md#expressions-that-can-fail).
* **Losing a right takes effect on all servers.** `REVOKE` is a schema change, so it [aborts](../catalog.md#which-transactions-a-schema-change-aborts) the writing transactions that relied on the right.

## Exit criteria

* [ ] In the Tier B test files about roles, privileges, passwords and row-level security, every statement passes in order-aware mode that needs only features built by now. Each exception is listed with its reason.
* [ ] Generated roles, grants and policies give each user the same rows and the same refusals as PostgreSQL 18.
* [ ] No generated query shows a row that a policy hides, in its result, its error or its number of rows. The check fails when a condition that can fail is run before the policy.
* [ ] In the simulation, a transaction that writes with a right that was taken away before it commits does not commit, on any server.
