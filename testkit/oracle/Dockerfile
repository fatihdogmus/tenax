# The PostgreSQL oracle: the official PostgreSQL 18.6 image plus what its regression suite needs and
# the image lacks. The server and psql themselves are not changed. compose.yaml builds it.
#
# "regress" is a second build context: third_party/postgres-regress.

FROM postgres:18.6@sha256:e3d24f6906d0760bf4da0dae872415391ededefad23fd471c47dc53b0ddf3c42 AS build
RUN apt-get update --quiet=2 \
    && DEBIAN_FRONTEND=noninteractive apt-get install --quiet=2 --no-install-recommends \
        bison bzip2 flex gcc libc6-dev make perl
ADD --checksum=sha256:555610c24d53e4316da5b7d3fc25c279d96856d5e0e23ee308c328c5fa881d9f \
    https://ftp.postgresql.org/pub/source/v18.6/postgresql-18.6.tar.bz2 /build/postgresql.tar.bz2
RUN mkdir /build/postgresql \
    && tar --extract --bzip2 --strip-components=1 \
        --file=/build/postgresql.tar.bz2 --directory=/build/postgresql

# The vendored suite must be the released one. Its checksum list could be written anew after an edit,
# but that would not get past this comparison.
COPY --from=regress . /build/vendored
RUN cp /build/postgresql/COPYRIGHT /build/postgresql/src/test/regress/COPYRIGHT \
    && diff --recursive /build/postgresql/src/test/regress /build/vendored

# regress.so holds the C functions the tests declare. pg_regress is PostgreSQL's own runner, used to
# cross-check ours. Neither needs the libraries that are configured out here.
WORKDIR /build/postgresql
RUN ./configure --quiet --without-icu --without-readline --without-zlib \
    && make --silent --jobs="$(nproc)" -C src/interfaces/libpq all \
    && make --silent --jobs="$(nproc)" -C src/test/regress all

FROM postgres:18.6@sha256:e3d24f6906d0760bf4da0dae872415391ededefad23fd471c47dc53b0ddf3c42
# Without these locales collate.linux.utf8 skips itself. It uses the last one as plain "tr_TR".
RUN localedef --inputfile=de_DE --charmap=UTF-8 de_DE.UTF-8 \
    && localedef --inputfile=sv_SE --charmap=UTF-8 sv_SE.UTF-8 \
    && localedef --inputfile=tr_TR --charmap=UTF-8 tr_TR.UTF-8 \
    && localedef --inputfile=tr_TR --charmap=ISO-8859-9 tr_TR
COPY --from=build --chown=postgres:postgres /build/vendored /regress
COPY --from=build /build/postgresql/src/test/regress/regress.so /regress-lib/
COPY --from=build /build/postgresql/src/test/regress/pg_regress /regress-lib/
# Tests write files here, from the server and from psql. A new volume copies the owner.
RUN install --directory --owner=postgres --group=postgres /regress-build
