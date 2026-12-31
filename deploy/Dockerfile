# The image of Tenax: the program, FoundationDB's client library, never its server (ADR-0078), and the few files
# of Ubuntu that both need. It has no shell and no package manager (docs/choices.md).
#
# The program and the library are built or downloaded outside, as testkit/README.md says, and compose.servers.yaml
# names their folders. The machine that builds the program must not have a newer C library than Ubuntu here.
#
# Building again takes the newest version of each file from Ubuntu. Docker does so only with --no-cache.
FROM scratch AS chisel-amd64
ADD --checksum=sha256:caa1f84ef144c3311d95ee464c1b72dd237e99055a8c58b791a5591abd42d9a1 \
    https://github.com/canonical/chisel/releases/download/v1.5.1/chisel_v1.5.1_linux_amd64.tar.gz /chisel.tar.gz

FROM scratch AS chisel-arm64
ADD --checksum=sha256:081cd2fb438f735cc79a0e6310ffe43f3a06abb312027a7e4b59afa7a2399769 \
    https://github.com/canonical/chisel/releases/download/v1.5.1/chisel_v1.5.1_linux_arm64.tar.gz /chisel.tar.gz

ARG TARGETARCH
FROM chisel-${TARGETARCH} AS chisel

FROM ubuntu:26.04@sha256:a8417def3fc37c2d8cf513fe69ef871d415a45a27847779fae461c5047710edd AS files
COPY --from=chisel /chisel.tar.gz /
# Which files of a package belong together.
ADD https://github.com/canonical/chisel-releases.git#479012c3b11526620f97fc0295d6a120afa69db1 /release
# tzdata-legacy has the old names of time zones, such as US/Pacific.
# chisel downloads from Ubuntu's servers, which sometimes do not answer, so it gets three tries.
RUN tar --extract --gzip --file /chisel.tar.gz --directory /usr/bin chisel \
 && for seconds in 0 10 30; do \
        sleep $seconds; \
        mkdir /files \
         && chisel cut --release /release --root /files libc6_libs zlib1g_libs tzdata_zoneinfo tzdata-legacy_zoneinfo \
         && exit 0; \
        rm -r /files; \
    done; \
    exit 1

FROM scratch
COPY --from=files /files /
COPY --from=client --chmod=644 libfdb_c.so /usr/lib/libfdb_c.so
COPY --from=program --chmod=755 tenax /usr/bin/tenax

USER 10001:10001
EXPOSE 5432 8080
ENTRYPOINT ["/usr/bin/tenax"]
