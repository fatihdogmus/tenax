# Milestone 11.3: Full-Text Search & GIN Indexes

[Back to Milestone 11](milestone-11.md)

* **Full-text search:** `tsvector` and `tsquery`, the parser, dictionaries and configurations, ranking and highlighting. Check the licence of each dictionary and stemmer that is taken over, and list it in `NOTICE`.
* **GIN inverted indexes** ([B-tree indexes first](../choices.md#b-tree-indexes-first)) on FDB for `jsonb`, arrays, and full-text search, with the [planned key](../storage.md#index-families), whose `category` keeps empty values and `NULL` findable.
* **The extension `btree_gin`,** built in and [earlier than the others](../choices.md#btree_gin-before-the-other-extensions), for Temporal's search database in [12.4](milestone-12.4.md): `CREATE EXTENSION btree_gin`, and its GIN operator classes for single values, for every type that Tenax has by then. Such a column can then stand beside an array or a text in one GIN index.
* **Building them online** with [Milestone 8](milestone-8.md)'s backfill. One row can have very many entries, so the size of a batch counts entries and not rows.
* **Conflicts:** two transactions that write different rows with the same word must both commit.

## Exit criteria

* [ ] In the Tier B test files about full-text search and GIN indexes, every statement passes in order-aware mode that needs only features built by now. Each exception is listed with its reason.
* [ ] The metamorphic planner property holds for GIN: a search through the index gives the same rows as a full scan, also for empty values, `NULL` and queries that match everything.
* [ ] Multi-node Blood DST passes for GIN online index backfill under concurrent `jsonb`/array updates and partitions.
* [ ] `btree_gin` gives the same rows and errors as the real extension in the PostgreSQL container, for each of its operator classes whose type Tenax has.
* [ ] The data checker finds a GIN entry that was removed or added on purpose.
