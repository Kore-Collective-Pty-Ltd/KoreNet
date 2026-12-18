FROM node:22-bookworm-slim@sha256:83f487e0a63425e5b4d146fb5e5be574bcbe1b7b843d3ebafdd95eaf7767a7e5 AS diagnostic
RUN apt-get update && apt-get install -y --no-install-recommends build-essential python3 ca-certificates xz-utils patch && rm -rf /var/lib/apt/lists/*
WORKDIR /probe
ADD --checksum=sha256:f9c65aa9c852eb8255b636fd9f07ce1c406f061ec19a2e7d508b318ca0c907d1 https://github.com/zlib-ng/zlib-ng/archive/refs/tags/2.3.3.tar.gz /probe/zlib-ng.tar.gz
ADD --checksum=sha256:38e9f9f9d0091f670d152194052d4b627e266fd95a44ecdfb878c45201d65499 https://github.com/zlib-ng/zlib-ng/commit/c6df39a06a4d6aa701b25bd4b6b146dde4156e02.patch /probe/crc-fix.patch
COPY zlib-ng-regression.c /probe/check.c
RUN set -eu; tar -xzf zlib-ng.tar.gz; cd zlib-ng-2.3.3; \
    ./configure --zlib-compat --static; make -j4; \
    cc -O2 -I. /probe/check.c ./libz.a -o /probe/check; \
    for scenario in combine-negative generate-negative combine-minimum generate-minimum; do \
      set +e; /probe/check "$scenario"; status=$?; set -e; \
      test "$status" -eq 142; printf 'BASELINE %s: bounded timeout confirmed\n' "$scenario"; \
    done; \
    patch --batch --fuzz=0 -p1 < /probe/crc-fix.patch; make -j4; make check; \
    cc -O2 -I. /probe/check.c ./libz.a -o /probe/check; \
    for scenario in combine-negative generate-negative combine-minimum generate-minimum; do \
      /probe/check "$scenario"; \
    done