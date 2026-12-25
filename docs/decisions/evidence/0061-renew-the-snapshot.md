# Evidence for ADR-0061: can a transaction outlive five seconds by renewing its snapshot?

Record: [ADR-0061](../0061-renew-the-snapshot.md). December 2026.

**Yes.** A model checked in every state and experiments on a real FoundationDB 8.0.1 cluster agree. The first draft of the idea left out rules without
which an implementation would sometimes return wrong data. They are listed under [What the proof added](#what-the-proof-added).

* [In plain language](#in-plain-language)
* [What the proof added](#what-the-proof-added)
* [What it costs, and where it ends](#what-it-costs-and-where-it-ends)
* [Evidence 1: the model](#evidence-1-the-model)
* [Evidence 2: the real cluster](#evidence-2-the-real-cluster)
* [Evidence 3: FoundationDB's source](#evidence-3-foundationdbs-source)
* [What this does not prove](#what-this-does-not-prove)
* [Reproduce](#reproduce)

## In plain language

A transaction works on a photo of the database, its *snapshot*. FoundationDB throws photos away after five seconds. To *renew* means: before
the photo is too old, ask FoundationDB "has anything that I looked at changed since?". If not, the transaction carries on with a newer photo.
If yes, it fails with `40001`, and the application tries again.

The question is asked by a small extra commit, the *helper*. It changes no data. FoundationDB answers with a version number `V`, the place of
the helper in the order of all commits.

**The one number that matters.** FoundationDB often gives the same version to several commits. So a change by somebody else can carry the
same number `V` and still come after our question. A transaction must therefore continue at `V - 1`, not at `V`:

| One renewal and one write to the same row, sent at the same moment, 1,000 times | Updates lost |
|---|---|
| Continue at `V` | **488** |
| Continue at `V - 1` | **0** |

This is not a rare accident. It went wrong every time the helper came first. And nobody would have noticed: all these commits reported success.

## What the proof added

Numbers 1 to 4 prevent wrong results. The others prevent needless errors or wrong expectations.

1. **What is read while the helper runs must not slip through.** The helper vouches only for the reads it was given. A row that arrives later
   belongs to the old snapshot, and nobody has checked it. While a helper runs, finished reads must wait. When it succeeds, those it did not cover
   are thrown away and read again at `V - 1`. Without this rule the model finds a lost update.
2. **Some things are read without being recorded,** such as `\xff/metadataVersion`, rows read ahead, and the epoch of a sequence. They need a rule
   each, because no helper covers them.
3. **An answer belongs to one helper.** If a helper was given up, its late answer must never be taken for the answer of its replacement.
4. **"Unknown" and "not checked" are not "yes".** After an unknown result, send another helper from the *old* version. The helper must also never go
   through FoundationDB's usual retry loop, because that loop takes a fresh version and forgets the reads.
5. **One shared key is enough for all helpers,** but it must be one that nobody ever reads. A helper that writes the transaction's marker, or the rows
   it read, makes every later commit of that transaction fail.
6. **Renew after about 2.5 seconds.** The limit is sharp: a helper passed after 4.95 seconds and failed after 5.00. Half of the time must be left for
   a replacement.

After a failed renewal, reading on at the old version is safe for every transaction, not only for those that wrote nothing. A transaction that
wrote something would only fail later, so it fails at once.

## What it costs, and where it ends

| Question | Answer |
|---|---|
| One renewal, up to 100 reads recorded | About 2.4 ms |
| 1,000 / 10,000 / 110,000 single rows recorded | 4 ms / 26 ms / 370 ms, each time |
| The most it can hold | Between 110,000 and 120,000 single rows with 32-byte keys. This is the 10 MB limit. A scan of a range counts as one |
| 1,000 idle transactions, renewed every 3 s, 10 rows each | About a fifth of a core more on each of the two FoundationDB processes that handle commits. Other clients hardly notice, also not with 100 rows each |
| 1,000 idle transactions with 1,000 rows each | Too much for one Tenax server: its FoundationDB client uses about 1.4 cores, renewals take 0.6 to 1.3 s, and in one of three runs 38 of 6,524 came too late |
| 10,000 renewals at the same moment | All pass, the last answer after 0.28 s |
| The cluster loses a process and recovers | Commits stopped for 2.5 and 4.1 s. Afterwards **every** open transaction that wants to write must start again. One that only reads can finish what it reads at its old version |

So this helps transactions that are slow or idle while their data is quiet. It does not help a long transaction on busy data, and it does not lift
the 10 MB limit.

## Evidence 1: the model

A model, today in [`testkit prove`](../../../testkit/README.md#proofs), describes the protocol, FoundationDB and the marker with its fence
([ADR-0021](../0021-commit-marker-and-fence.md)) as a state machine. Blood's `pkg/verify` visits every state that can be reached.

**What it contains**

* Two or three SQL transactions, one or two keys. Each may read, write without reading, only read, renew at any moment and any number of times, commit,
  and stop at any point.
* Batches: a commit joins the open batch, before or after others, or opens a new one. All of a batch share one version. Up to two batches are checked
  but not visible yet. An answer arrives only after its version is visible, as in FoundationDB.
* Reads in flight: a read can be started, a renewal can pass, and the read arrives.
* Lost answers of helpers, final commits and fences. A helper given up can land later, also after its replacement and beside the final commit.
* A reader whose renewal failed reads on at its old version.

**What is checked in every state**

1. *Strict serializability.* There is one order of all transactions that took effect which explains every value read and the final data, and in which a
   transaction that ended before another began comes first. All orders are tried. Transactions that only read are included.
2. *Told the truth.* Whoever is told "committed" did commit, and whoever is told "not committed" never does, not even later.
3. *Open transactions.* The reads so far all come from one version, and fit an order as in 1. This also covers transactions that fail later.

**Runs without a mistake.** None found a violation:

| Transactions (renewing) | Keys | Open batches | Lost answers | States | Steps |
|---|---|---|---|---|---|
| 2 (2) | 2 | 2 | helpers, commits | 24,466,017 | 161,620,584 |
| 2 (2) | 2 | 2 | none, renewals counted | 177,722 | 777,677 |
| 2 (1) | 1 | 1 | helpers, commits, fences | 604,766 | 3,450,987 |
| 3 (1) | 1 | 1 | helpers, commits | 3,347,498 | 17,607,104 |
| 3 (1) | 2 | 1 | none, renewals counted | 5,856,565 | 22,398,524 |
| 2 (2) | 1 | 2 | helpers, commits; versions not merged, at most 6 | 3,230,816 | 12,565,153 |

The first five have no limit on the number of versions or renewals: versions that nobody needs any more are merged. The last run checks the same
protocol without merging. The first run took 223 seconds and 10.5 GB of memory.

Two larger runs were stopped before the end. They had found no violation, but they are not proofs: three transactions with two keys and lost answers
(30 million states), and two transactions that both renew, with two open batches and lost fences (20 million states).

The program also counts situations, to show that the interesting ones happen. In the first run, a write shares the version of a helper that read its
key in 305,757 states, a read is in flight across a renewal in 7,773,193, and an abandoned helper is still in flight after its replacement moved the
transaction in 7,895,552. In the second run, a writer renewed at least once and committed in 46,378 states.

**Mistakes built in on purpose**

| Mistake | Shortest wrong run | What goes wrong |
|---|---|---|
| Continue at `V` instead of `V - 1` | 12 steps | Lost update |
| The helper leaves out one read | 14 | Lost update |
| The helper has no write-conflict range, and its "success" is believed | 11 | FoundationDB checks nothing. Lost update |
| The reads are forgotten after a renewal | 12 | The final commit checks nothing. Lost update |
| The second helper checks only what was read since the first | 16 | Misses a write at the version of the first helper. Lost update |
| A read in flight is used although no helper covered it | 15 | Lost update |
| More was recorded while the helper ran, and it is moved anyway | 15 | Lost update |
| An object is first used after a renewal, through the old catalog | 15 | Old and new state mixed |
| The helper starts at a fresh version | 13 | Changes before that version are not seen. Lost update |
| An unknown answer counts as success | 11 | Lost update |
| The late answer of an abandoned helper is taken for the new one's | 17 | Lost update |
| After an unknown final commit, no fence | 5 | Told "not committed", and it commits later |
| The marker of a fence is taken for that of a commit | 8 | Told "committed", and it never was |
| A transaction begins at a version older than a finished commit | 9 | Breaks real time. Shows that the check notices it |
| The helper writes the rows that were read | none in 41,102 states | Safe, but no renewed writer ever commits |
| The helper writes the transaction's own marker | none in 3,565,598 states | Safe, but no renewed writer ever commits |

The most important one, as the program prints it:

```text
1. A begins at version 0
2. A starts to read x at version 0
3. A uses that read of x: the first value
4. A sends a helper at version 0 for x
5. FoundationDB checks the helper of A (reads x since version 0): passes in a new batch, version 1
6. B begins at version 0
7. B commits a write of x
8. FoundationDB checks the final commit of B (reads nothing since version 0, writes x): passes in the same batch, version 1
9. version 1 becomes visible
10. A hears that its helper passed and continues at version 1
11. A commits a write of x
12. FoundationDB checks the final commit of A (reads x since version 1, writes x): passes in a new batch, version 2
END: A took effect, saw x = the first value, wrote x; B took effect, saw nothing, wrote x
```

A never saw the value of B and overwrote it. At `V - 1` = 0, step 12 would have found the write of B. `renewal break` prints the other runs.

**Why it holds beyond small cases.** This is an argument, not a machine proof. One sentence stays true: *everything recorded has the value it has at
the current version.* A helper that passes at `V` shows that no recorded key changed after the old version in any version below `V`, so the sentence is
also true at `V - 1`. Reads made later happen at `V - 1` itself. The final commit asks FoundationDB about everything recorded since `V - 1`, which is
what an ordinary FoundationDB transaction does.

**Review.** A separate reviewer tried to break the model by reading it. They found no wrong run and no fault in the merging of versions. Their eleven
findings led to rules 1 and 2 above, to lost fences and the check of open transactions, and to stricter tests, counters and mistakes. All numbers here
are from after those changes. The first three runs, all built-in mistakes and the two races below were then repeated from a fresh build by somebody
else, with the same results.

## Evidence 2: the real cluster

FoundationDB 8.0.1, three server processes (storage, log, everything else) in containers on one shared Linux machine with 32 CPUs. The client was a small
Blood program over the official C library, API version 800. It is not kept, because the tests of Milestones 2 and 3 replace it. There was no real network
between the processes, so real latencies will be higher.

**1. Long transactions.** Every transaction reads five keys, renews every 3 seconds, reads one more key each time, and reads everything again at `V - 1`
to compare. Another client changes a key of every second transaction at a random time, half of them just when a helper is under way.

| | 30 s, 400 transactions | 300 s, 200 transactions |
|---|---|---|
| Renewals that passed | 3,089 | 14,985 |
| Undisturbed: committed | 200 of 200 | 100 of 100 |
| Disturbed: refused with a conflict | 200 of 200 (185 by a helper, 15 by the final commit) | 100 of 100 (99 and 1) |
| Committed by mistake | 0 | 0 |
| Reads that differed after a renewal | 0 | 0 |

**2. Commits that share a version.** They do, all the time. One pair at a time, a helper that reads a key and a write to that key, sent together:

| 1,000 rounds of one key | Continue at `V` | Continue at `V - 1` |
|---|---|---|
| Helper and write both passed, always at the same version | 488 | 488 |
| Final commit passed | 488 | 0 (all refused, rightly) |
| **Lost updates** | **488** | **0** |

With 200 keys at once and 100 rounds, up to 118 commits shared a version, and 9,791 of 20,000 updates were lost at `V`, none at `V - 1`.

**3. Reading at `V - 1`, and the edge.**

* 3,000 of 3,000 reads straight after the helper worked, median 0.59 ms (0.27 ms at a fresh version). After 10,000 renewals at one moment, all 10,000
  reads worked too.
* `metadataVersion` costs 0.27 ms at `V - 1`, against 0.03 ms at a fresh version, where the client already has the answer.
* A helper passed 4,950 ms after the snapshot (50 of 50) and failed from 5,000 ms on with error 1007, "too old". Reads lasted a little longer, up to
  5,250 ms in that run. Do not rely on it.

**4. Cost.** Each value is the median of 30 runs. A renewal pays both columns, and the new transaction must add the same ranges again:

| Conflict ranges, 32-byte keys | Bytes | Add the ranges | Helper commit |
|---|---|---|---|
| 1 | 136 | 0.00 ms | 2.2 ms |
| 10 | 937 | 0.01 ms | 2.1 ms |
| 100 | 8,947 | 0.06 ms | 2.4 ms |
| 1,000 | 89,047 | 0.66 ms | 3.5 ms |
| 10,000 | 890,047 | 9.5 ms | 17.0 ms |
| 50,000 | 4,450,047 | 40 ms | 92 ms |
| 100,000 | 8,900,047 | 100 ms | 237 ms |
| 110,000 | 9,790,047 | 108 ms | 262 ms |
| 120,000 | 10,680,047 | 119 ms | refused, error 2101, "too large" |

1,000 idle transactions, each renewed every 3 seconds, beside 20 clients that run short transactions:

| Idle transactions | One renewal, median / 99% | Short transactions per second | One of them, median / 99% |
|---|---|---|---|
| none | | 4,485 | 4.3 / 7.3 ms |
| 1,000 with 10 ranges | 2.6 / 24 ms | 4,021 | 4.3 / 10.2 ms |
| 1,000 with 100 ranges | 2.5 / 18 ms | 4,350 | 4.1 / 9.0 ms |
| 1,000 with 1,000 ranges | 674 / 1,636 ms | 3,809 | 5.0 / 9.4 ms |

Each line is one run, and the differences between the first three are within the noise of a shared machine. In the last line the limit was the client
process (142% CPU), not the cluster. One shared helper key was as fast as one key each.

**5. Recovery and unknown results.**

* We killed the process that runs the transaction system, twice. Commits stopped for 4.1 and 2.5 seconds. Helpers and commits under way ended with 1021,
  "unknown result". Versions jumped by about 100 million. A replacement helper at the old version then always failed with "too old" (20 of 20). Reads at
  versions from before the recovery still worked.
* We gave 1,000 helpers a time limit of 1 ms. 992 ended with 1031, "timed out", and all 992 landed anyway. The replacement at the same old version passed
  1,000 times, and so did the final commit. All abandoned helpers landed no later than their replacement. We could not make one land after it, so that
  case is covered only by the model.
* A helper without a write-conflict range reports success and version -1. It was never checked.

## Evidence 3: FoundationDB's source

Tag 8.0.1, paths below the repository's root:

| Fact | Place |
|---|---|
| All commits of a batch get one version | `fdbserver/commitproxy/CommitProxyServer.cpp:2036-2043` |
| The answer is sent after the version is visible | the same file, `:2016`, before the loop above |
| Within a batch, only earlier commits that passed can cause a conflict | `fdbserver/resolver/ConflictSet.cpp:913-938` |
| "Too old" is decided by the read version, and only if there are read ranges | the same file, `:805` |
| A commit without writes and write ranges returns at once, unchecked, with version -1 | `fdbclient/NativeAPI.cpp:4822-4829` |
| Conflict ranges count towards the 10,000,000 bytes | the same file, `:4841-4860` |
| The client answers `metadataVersion` from memory only for exactly the same version | the same file, `:3647-3682` |
| A recovery jumps far ahead in versions, so older writers are too old | `fdbserver/clustercontroller/ClusterRecovery.cpp:1389` |

## What this does not prove

* **It is not a proof about Tenax's code,** because there is none yet. The model is our description of the protocol. An implementation can still break
  rule 1 or 2.
* **Bounds.** At most three transactions, two keys, two open batches, and one abandoned helper per transaction at a time.
* **Left out of the model:** time, the five-second limit, recoveries and needless conflicts are not steps of their own. They only make a request or a
  client stop, which the model allows at any point. `FOR UPDATE` is modelled as a write, ranges as single keys. Schema keys and foreign key reference keys
  are ordinary recorded reads here. The foreign key protocol of [ADR-0047](../0047-foreign-key-reference-key.md) still needs its own proof. A transaction
  does not read its own writes. The sweeper of old markers is missing.
* **The cluster** ran on one machine with one copy of the data, one storage server, and only a process kill as a fault. No network splits, no moving of
  data.

## Reproduce

The numbers above come from the program that lay in `evidence/0061-renew-the-snapshot/` up to commit `be7ac50`, with Blood 0.0.22. The model that
replaced it is run with [`testkit prove`](../../../testkit/README.md#proofs). The first `prove` needs 10.5 GB of memory:

```sh
blood check
blood test
blood build renewal.main --release -o renewal
./renewal break
./renewal prove --max-states 30000000
./renewal prove --count-moves --no-lost-answers
./renewal prove --keys 1 --batches 1 --renewing 1 --lost-fences
./renewal prove --txns 3 --renewing 1 --keys 1 --batches 1
./renewal prove --txns 3 --renewing 1 --keys 2 --batches 1 --no-lost-answers --count-moves
./renewal prove --keys 1 --plain-versions 6 --count-moves
```

In Milestone 2 the model moves into the tests of `tenax-txn`. In Milestone 3 it calls the real decision function there instead of its own copy.
Only then does it protect the code.
