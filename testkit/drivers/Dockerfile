# The real drivers that Tenax is tested with: one program for each in /drivers, started as
# `/drivers/NAME HOST PORT`. compose.yaml builds it.

FROM postgres:18.6@sha256:e3d24f6906d0760bf4da0dae872415391ededefad23fd471c47dc53b0ddf3c42 AS build
RUN apt-get update --quiet=2 \
    && DEBIAN_FRONTEND=noninteractive apt-get install --quiet=2 --no-install-recommends \
        bzip2 gcc libc6-dev unzip
ADD --checksum=sha256:555610c24d53e4316da5b7d3fc25c279d96856d5e0e23ee308c328c5fa881d9f \
    https://ftp.postgresql.org/pub/source/v18.6/postgresql-18.6.tar.bz2 /build/postgresql.tar.bz2
ADD --checksum=sha256:df7bcaeacddfe33dd05bf8d83b1ea575af3a1f79346f6a675f5f78d32eccc94e \
    https://files.pythonhosted.org/packages/fb/b2/6d06a808607fd17bd53f2ea5af1f743b59ec798b3619d4fec29e6804f826/psycopg-3.3.11-py3-none-any.whl \
    /build/psycopg.whl
# Only libpq's headers. The library itself is the one of the image, which the final stage has too.
RUN mkdir /build/postgresql /build/python \
    && tar --extract --bzip2 --strip-components=1 \
        --file=/build/postgresql.tar.bz2 --directory=/build/postgresql \
        postgresql-18.6/src/include/postgres_ext.h \
        postgresql-18.6/src/interfaces/libpq/libpq-fe.h \
    && unzip -q /build/psycopg.whl -d /build/python
COPY libpq.c /build/libpq.c
RUN gcc -Wall -Wextra -Werror \
        -I/build/postgresql/src/include -I/build/postgresql/src/interfaces/libpq \
        -o /build/libpq /build/libpq.c -l:libpq.so.5

FROM eclipse-temurin:25.0.5.1_2-jdk-noble@sha256:4b8048a40721206a8880e8cd3a6a699fb3d94be4afb5c8ff587bbd8b303149a1 AS java
WORKDIR /build
ADD --checksum=sha256:9776fca62dfc84f312d5c1aff9791f6f3cf56d518a8eca4a3a8dca7a95ef8881 \
    https://repo1.maven.org/maven2/org/postgresql/postgresql/42.7.15/postgresql-42.7.15.jar postgresql.jar
COPY jdbc/Driver.java jdbc/DriverMetadata.java ./
# --strip-java-debug-attributes, because --strip-debug also strips native code and needs objcopy.
RUN javac -Xlint:all -Werror -classpath postgresql.jar -d classes Driver.java DriverMetadata.java \
    && jlink --add-modules java.base,java.sql,java.naming,java.management,java.security.jgss,java.security.sasl \
        --strip-java-debug-attributes --no-header-files --no-man-pages --compress=zip-6 --output runtime

FROM rust:1.100.1-slim-trixie@sha256:ad7ede69a91f2774ba938f9beeb7971568f056854f269b7be7b27cfb4d72062e AS rust
WORKDIR /build
COPY tokio/Cargo.toml tokio/Cargo.lock ./
# The dependencies get a layer of their own, built with an empty program.
RUN mkdir src \
    && echo 'fn main() {}' > src/main.rs \
    && cargo build --release --locked
COPY tokio/src src
# The copied file may be older than the empty program, and Cargo would then not build it.
RUN touch src/main.rs \
    && cargo build --release --locked

FROM postgres:18.6@sha256:e3d24f6906d0760bf4da0dae872415391ededefad23fd471c47dc53b0ddf3c42
RUN apt-get update --quiet=2 \
    && DEBIAN_FRONTEND=noninteractive apt-get install --quiet=2 --no-install-recommends python3 \
    && rm -rf /var/lib/apt/lists/*
COPY --chmod=755 psql.sh /drivers/psql
COPY --from=build /build/libpq /drivers/libpq
COPY --chmod=755 driver.py /drivers/psycopg
COPY --from=build /build/python /drivers/python
COPY --from=java /build/runtime /drivers/java/runtime
COPY --from=java /build/classes /drivers/java/classes
COPY --from=java --chmod=644 /build/postgresql.jar /drivers/java/postgresql.jar
COPY --chmod=755 <<'EOF' /drivers/jdbc
#!/bin/sh
exec /drivers/java/runtime/bin/java -Duser.timezone=Europe/Istanbul \
    -classpath /drivers/java/classes:/drivers/java/postgresql.jar Driver "$@"
EOF
COPY --from=rust /build/target/release/tokio-postgres-driver /drivers/tokio-postgres
ENV PYTHONPATH=/drivers/python
USER postgres
ENTRYPOINT []
