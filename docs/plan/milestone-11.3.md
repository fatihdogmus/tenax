# Milestone 11.3: Full-Text Search & GIN Indexes

[Back to Milestone 11](milestone-11.md)

* **Full-text search:** `tsvector` and `tsquery`, the parser, dictionaries and configurations, ranking and highlighting. Check the licence of each dictionary and stemmer that is taken over, and list it in `NOTICE`.
* **GIN inverted indexes** ([B-tree indexes first](../choices.md#b-tree-indexes-first)) on FDB for `jsonb`, arrays, and full-text search, with the [planned key](../storage.md#index-families), whose `category` keeps empty values and `NULL` findable.
* **Building them online** with [Milestone 8](milestone-8.md)'s backfill. One row can have very many entries, so the size of a batch counts entries and not rows.
* **Conflicts:** two transactions that write different rows with the same word must both commit.

## Exit criteria

* [ ] In the Tier B test files about full-text search and GIN indexes, every statement passes in order-aware mode that needs only features built by now. Each exception is listed with its reason.
* [ ] The metamorphic planner property holds for GIN: a search through the index gives the same rows as a full scan, also for empty values, `NULL` and queries that match everything.
* [ ] Multi-node Blood DST passes for GIN online index backfill under concurrent `jsonb`/array updates and partitions.
* [ ] The data checker finds a GIN entry that was removed or added on purpose.
