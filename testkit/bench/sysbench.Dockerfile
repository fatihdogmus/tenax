# sysbench, unmodified, for the sysbench OLTP workload (docs/benchmarks/README.md).
FROM postgres:18.6@sha256:e3d24f6906d0760bf4da0dae872415391ededefad23fd471c47dc53b0ddf3c42
ADD --checksum=sha256:153583af3e01787d4150c943d25acb741f4a7344dda29d241ed6d527424a920f \
    https://snapshot.debian.org/archive/debian/20250208T030928Z/pool/main/s/sysbench/sysbench_1.0.20+ds-7_amd64.deb /packages/
ADD --checksum=sha256:bff40b395d3036deb69e55d25ccf780e01b4e874c7738bea3e1a824be01c3f09 \
    https://snapshot.debian.org/archive/debian/20250208T030928Z/pool/main/l/luajit/libluajit-5.1-2_2.1.0+openresty20250117-2_amd64.deb /packages/
ADD --checksum=sha256:4e3434e50f7a5b54454217e18bd7ce0c03296d21bcb4f2e0ad8d44dbcc7b3f4f \
    https://snapshot.debian.org/archive/debian/20250208T030928Z/pool/main/l/luajit/libluajit-5.1-common_2.1.0+openresty20250117-2_all.deb /packages/
ADD --checksum=sha256:490c8a2d116001a5f3b0a6d7a7aabf6a7b629366590dc5c3f75b078e931dd129 \
    https://snapshot.debian.org/archive/debian/20250208T030928Z/pool/main/liba/libaio/libaio1t64_0.3.113-8+b1_amd64.deb /packages/
ADD --checksum=sha256:a4e36be39be45d6f5267ac71b92d7eecd40a15f25d52a0bfb9c5eaca1b90e534 \
    https://snapshot.debian.org/archive/debian/20250208T030928Z/pool/main/m/mysql-defaults/mysql-common_5.8+1.1.1_all.deb /packages/
ADD --checksum=sha256:3b369e2ccfcf7477021874d8ef25816ec2685a99994e4b1041f67934bfc95d80 \
    https://snapshot.debian.org/archive/debian-security/20261228T211859Z/pool/updates/main/m/mariadb/libmariadb3_11.8.10+ds-0+deb13u1_amd64.deb /packages/
ADD --checksum=sha256:f4a2e66456dbc983f7c26514896e656e11f61a2e25bf5eca56d06700b26c5644 \
    https://snapshot.debian.org/archive/debian-security/20261228T211859Z/pool/updates/main/m/mariadb/mariadb-common_11.8.10+ds-0+deb13u1_all.deb /packages/
RUN dpkg --install /packages/*.deb && rm --recursive /packages
