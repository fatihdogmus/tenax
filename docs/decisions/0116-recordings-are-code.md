---
status: accepted
date: 2026-12-25
decision-makers: owner
amends: ADR-0045 (what counts as code)
---

# ADR-0116: A recording of an application's SQL counts as its code

## Context and problem

Tenax replays statements that were recorded from real applications. Such a recording contains the SQL text of the application, often thousands of its
queries. [ADR-0045](0045-no-copyleft-code.md) says from which projects code may be copied, but does not mention recordings. Which ones may be in this public repository?

## Considered options

* **Treat a recording like the application's code**
* **Treat it as output,** which any program may produce

## Decision

We chose **to treat it like code**, because that is the careful reading.

* **In the repository,** with an entry in `NOTICE`: applications under the MIT, BSD or Apache licence, such as Gitea, Keycloak, Temporal, Fineract, Healthchecks and Umami.
* **Never in the repository, nor as a CI artifact:** all others, such as Redmine (GPL), Nextcloud and Synapse (AGPL). We commit only our own configuration, the exact
  version of the image and the expected number of statements. Whoever needs the recording makes it again.
* Running these applications is allowed, as before.

### Consequences

* Good, because nobody has to argue about the licence of Tenax later.
* Bad, because CI cannot replay Redmine, Nextcloud and Synapse unless it records them itself.

## More information

This is a careful reading of the licences, not legal advice. Files under the MPL, a licence between the two groups, stay out as well, until there is a reason to look at
it again.
