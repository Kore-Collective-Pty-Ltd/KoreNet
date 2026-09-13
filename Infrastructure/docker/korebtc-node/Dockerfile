# Reproducible build of the deployed korebtc-node image.
#
# The running image (korebtc-node:27.0-1.0.0, built 2026-04-22) is not
# reproducible from anything in this repo: the two existing Bitcoin Dockerfiles
# install to /usr/local/bin and /usr/local/bitcoin/bin, while the deployed image
# is Debian 12 with the full tarball bin set at /opt/bitcoin-27.0/bin. This file
# reproduces the deployed layout so the image has a source of truth.
#
# No ENTRYPOINT: the chart supplies
#   ["bitcoind","-datadir=/data/bitcoin","-conf=/data/bitcoin/bitcoin.conf"]
# and bitcoin.conf is rendered by the render-conf init container.
FROM debian:12-slim

ARG BITCOIN_VERSION=27.0
ARG UID=1000
ARG GID=1000

ENV PATH="/opt/bitcoin-${BITCOIN_VERSION}/bin:${PATH}"

RUN apt-get update && apt-get install -y --no-install-recommends \
        ca-certificates curl \
    && rm -rf /var/lib/apt/lists/*

# The deployed image ships no bitcoin-qt (GUI) but does keep test_bitcoin.
RUN set -eux; \
    base="https://bitcoincore.org/bin/bitcoin-core-${BITCOIN_VERSION}"; \
    archive="bitcoin-${BITCOIN_VERSION}-x86_64-linux-gnu.tar.gz"; \
    cd /tmp; \
    curl -fsSL "${base}/${archive}" -o "${archive}"; \
    curl -fsSL "${base}/SHA256SUMS" -o SHA256SUMS; \
    grep "  ${archive}$" SHA256SUMS > SHA256SUMS.selected; \
    test -s SHA256SUMS.selected; \
    sha256sum --check --status SHA256SUMS.selected; \
    tar -xzf "${archive}" -C /opt; \
    rm -rf /tmp/*; \
    rm -f "/opt/bitcoin-${BITCOIN_VERSION}/bin/bitcoin-qt"; \
    test ! -e "/opt/bitcoin-${BITCOIN_VERSION}/bin/bitcoin-qt"; \
    ls /opt/bitcoin-${BITCOIN_VERSION}/bin

RUN groupadd -g "${GID}" bitcoin \
    && useradd -u "${UID}" -g "${GID}" -m -s /usr/sbin/nologin bitcoin \
    && mkdir -p /data/bitcoin \
    && chown -R "${UID}:${GID}" /data

# Fail the build, not the deploy, if the binaries are not runnable.
RUN bitcoind -version | head -1 && bitcoin-cli -version | head -1

USER ${UID}:${GID}
WORKDIR /data/bitcoin
