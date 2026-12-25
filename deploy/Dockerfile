# The image of Tenax: the program and FoundationDB's client library, never its server (ADR-0078).
#
# Both are built or downloaded outside, as testkit/README.md says, and compose.servers.yaml names their
# folders. The base must not have an older C library than the machine that built the program.
FROM ubuntu:26.04@sha256:a8417def3fc37c2d8cf513fe69ef871d415a45a27847779fae461c5047710edd

COPY --from=client --chmod=644 libfdb_c.so /usr/lib/libfdb_c.so
COPY --from=program --chmod=755 tenax /usr/bin/tenax

USER 10001:10001
EXPOSE 5432 8080
# No shell in between, so the program itself gets the signals.
ENTRYPOINT ["/usr/bin/tenax"]
