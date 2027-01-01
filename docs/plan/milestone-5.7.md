# Milestone 5.7: The Whole Code Reviewed

[Back to Milestone 5](milestone-5.md)

No new feature. Until now each change was reviewed alone, when it was made. This part reads the whole project once, after everything of Milestone 5 works together, and repairs what it finds.

The code is cut into small slices, and each slice is read in full five times, with one question each time:

* **Bugs:** results, errors or effects that differ from PostgreSQL or from the documents, races, leaks, and failures that nobody handles.
* **Code that is not needed:** checks for states that cannot occur, dead code, two ways to do the same thing, and layers without a purpose.
* **Slow tests:** tests that take much longer than what they prove is worth, and work that many tests repeat.
* **Speed:** work that grows faster than its input, copies, needless reads and round trips to FoundationDB, and waits while something is held.
* **Security:** whatever a client, a file or the network can send to crash a server, use up its memory, read what it may not, or get around a login.

A finding counts only when it was checked against the code twice, independently of the one who reported it. A claim about speed needs a measurement.

A weakness in security is not written into the public repository, an issue or a pull request before its repair is on `main`.

Two gaps in the memory budget are already known, and this part closes them:

* `ON DELETE` and `ON UPDATE` actions of foreign keys collect and sort the keys of all children before they change the first one; that memory must count towards the [budget of the statement](../server.md#the-memory-of-statements).
* While such actions run, the foreign keys that are still to be checked and the rows that `RETURNING` has kept must count towards it as well.

## Exit criteria

* [ ] Every file was read in full for each question that applies to it. What a reviewer did not read was given to another one.
* [ ] Every finding is confirmed or rejected, with the reason.
* [ ] Every confirmed bug and every confirmed weakness in security is repaired, with a test that fails before the repair.
* [ ] Every other confirmed finding is repaired, or has a place in a later milestone.
* [ ] The tests take less time than before and still check the same things: no property, goal or statement was lost.

## After this part

**The full comparison with CockroachDB, YugabyteDB and PostgreSQL** ([how it is run](../benchmarks/others/README.md)) runs on real machines, because it is [too heavy for the development machine](../choices.md#one-development-machine). `testkit bench-cluster` puts all nodes on one machine, so it must first learn to use several. Every database runs every workload at `SERIALIZABLE`. The results are committed, and nothing is published before.
