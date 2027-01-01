# BenchBase, unmodified, for YCSB and TPC-C derived (docs/benchmarks/README.md). Its last release is old, so this is one commit.
FROM eclipse-temurin:25.0.5.1_2-jdk-noble@sha256:4b8048a40721206a8880e8cd3a6a699fb3d94be4afb5c8ff587bbd8b303149a1 AS java

FROM java AS build
ADD --checksum=sha256:804c9b3018f2f230f4ebbb5d0ebfed28ca417650037736f13fe9212d406fc4bc \
    https://github.com/cmu-db/benchbase/archive/33c00473807ebd49304d114a6d769d2d2b2bbb34.tar.gz /source.tar.gz
RUN mkdir /source /benchbase && tar --extract --file /source.tar.gz --directory /source --strip-components 1
WORKDIR /source
RUN ./mvnw --batch-mode --no-transfer-progress clean package -P postgres -DskipTests -Dfmt.skip=true -Dmaven.compiler.release=23
# BenchBase reads the tables of a database that is not `POSTGRES` from HSQLDB, which only its tests bring along.
RUN tar --extract --file target/benchbase-postgres.tgz --directory /benchbase --strip-components 1 \
    && cp ~/.m2/repository/org/hsqldb/hsqldb/2.7.4/hsqldb-2.7.4.jar /benchbase/ \
    && echo "5fab2bb4384ac06b762638c8fa2740c944b8d080e4796c0c6c2af8b90dd4e5ad  /benchbase/hsqldb-2.7.4.jar" | sha256sum --check

FROM java
COPY --from=build /benchbase /benchbase
WORKDIR /benchbase
