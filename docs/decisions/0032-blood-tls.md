---
status: accepted
date: 2026-12-24
decision-makers: owner
---

# ADR-0032: Use Blood's own TLS and cryptography, behind a replaceable interface

## Context and problem

*TLS* is the standard way to encrypt a network connection. Phase 1 has password login with SCRAM, a method that does not send the password
itself, and no TLS. Phase 3 adds TLS, in Milestone 14. Blood has a TLS package, `pkg/tls`, and a cryptography library,
`std.crypto`. Neither is *audited*, which means checked by independent security experts. What does Tenax use?

## Considered options

* **Blood's own TLS and cryptography, behind a service interface**
* **OpenSSL**, a widely used C library for TLS
* **No TLS in Tenax**, and leave it to a proxy in front of it

## Decision

We chose **Blood's own `pkg/tls` and `std.crypto`, behind a service interface**. They bring less C code than OpenSSL and are easier to
simulate, and the interface lets an audited library replace them.

* Tenax is only the server side of TLS, and offers only TLS 1.3.
* Blood's TLS and cryptography are not audited. The README, the documentation and a log line at start, when TLS is on, must say so.

The details are in [architecture.md](../architecture.md#databases-security-and-deployment).

### Consequences

* Good, because an audited library can take their place without changing the rest of the server.
* Good, because it adds less C code than OpenSSL, and is easier to simulate.
* Bad, because the protection of client connections rests on code that nobody has audited.
* Bad, because a client that does not speak TLS 1.3 cannot use an encrypted connection.
* Bad, because until Milestone 14 connections are not encrypted by Tenax.

### Confirmation

Milestone 14 ends only when the security tests for TLS pass.

## Pros and cons of the options

### OpenSSL

* Good, because it is widely used.
* Bad, because it brings more C code and is harder to simulate.

### No TLS in Tenax

Why this was turned down was not written down at the time.

## More information

Written down after the fact, in December 2026. The decision first appears in commit `f6ac45d`.

Tenax is labelled "not for production until Blood is", and the unaudited cryptography is one of the reasons for that label.

Related: [ADR-0031](0031-databases-by-key-prefix.md) on the security of the FoundationDB cluster, and
[ADR-0042](0042-three-ffi-packages.md) on which packages may call C.
