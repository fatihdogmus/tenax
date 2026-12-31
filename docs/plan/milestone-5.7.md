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

## Exit criteria

* [ ] Every file was read in full for each question that applies to it. What a reviewer did not read was given to another one.
* [ ] Every finding is confirmed or rejected, with the reason.
* [ ] Every confirmed bug and every confirmed weakness in security is repaired, with a test that fails before the repair.
* [ ] Every other confirmed finding is repaired, or has a place in a later milestone.
* [ ] The tests take less time than before and still check the same things: no property, goal or statement was lost.
