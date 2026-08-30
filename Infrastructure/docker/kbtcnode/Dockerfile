FROM ubuntu:22.04

LABEL maintainer="KoreNet Sovereign Infrastructure"
LABEL kbitcoind="true"
LABEL version="27.0-1.0.0"
LABEL description="KoreNet Bitcoin Core 27.0 node with 2-of-3 federation challenge"

ARG BITCOIN_VERSION=27.0
ARG TARGETARCH=x86_64

ENV BITCOIN_DATA=/home/bitcoin/.bitcoin
ENV PATH="/usr/local/bitcoin/bin:${PATH}"

# Install runtime dependencies
RUN apt-get update && apt-get install -y --no-install-recommends \
    ca-certificates \
    curl \
    gnupg \
    jq \
    libzmq3-dev \
    python3 \
    python3-pip \
    xxd \
    && rm -rf /var/lib/apt/lists/*

# Download and verify Bitcoin Core against the upstream release manifest.
RUN set -ex && \
    case "${TARGETARCH}" in \
      amd64|x86_64) BITCOIN_ARCH="x86_64" ;; \
      arm64|aarch64) BITCOIN_ARCH="aarch64" ;; \
      *) echo "Unsupported TARGETARCH: ${TARGETARCH}" >&2; exit 1 ;; \
    esac && \
    BITCOIN_ARCHIVE="bitcoin-${BITCOIN_VERSION}-${BITCOIN_ARCH}-linux-gnu.tar.gz" && \
    RELEASE_URL="https://bitcoincore.org/bin/bitcoin-core-${BITCOIN_VERSION}" && \
    curl -fsSL "${RELEASE_URL}/${BITCOIN_ARCHIVE}" -o "/tmp/${BITCOIN_ARCHIVE}" && \
    curl -fsSL "${RELEASE_URL}/SHA256SUMS" -o /tmp/SHA256SUMS && \
    grep "  ${BITCOIN_ARCHIVE}$" /tmp/SHA256SUMS > /tmp/SHA256SUMS.selected && \
    test -s /tmp/SHA256SUMS.selected && \
    cd /tmp && sha256sum --check --status SHA256SUMS.selected && \
    tar -xzf "/tmp/${BITCOIN_ARCHIVE}" -C /tmp && \
    mkdir -p /usr/local/bitcoin/bin && \
    install -m 0755 -o root -g root -t /usr/local/bitcoin/bin /tmp/bitcoin-${BITCOIN_VERSION}/bin/* && \
    rm -rf "/tmp/${BITCOIN_ARCHIVE}" /tmp/bitcoin-${BITCOIN_VERSION} /tmp/SHA256SUMS /tmp/SHA256SUMS.selected

# Create bitcoin user (uid 1000)
RUN groupadd -r bitcoin --gid=1000 && \
    useradd -r -g bitcoin --uid=1000 --home-dir=/home/bitcoin --shell=/bin/bash bitcoin && \
    mkdir -p /home/bitcoin/.bitcoin && \
    chown -R bitcoin:bitcoin /home/bitcoin

# Federation init script
# Validates 2-of-3 pubkey threshold before enabling RPC.
# Reads env vars:
#   KOREBTC_FEDERATION_PUBKEYS  — newline-separated list of 3 compressed pubkeys (hex)
#   KOREBTC_FEDERATION_THRESHOLD — minimum signatures required (default: 2)
#   KOREBTC_RPC_USER            — RPC username (injected from K8s secret)
#   KOREBTC_RPC_PASSWORD        — RPC password (injected from K8s secret)
#   KOREBTC_NETWORK             — signet|mainnet|testnet (default: signet)
#   KOREBTC_EXTRA_ARGS          — additional bitcoind flags
COPY docker-entrypoint.sh /usr/local/bin/docker-entrypoint.sh
RUN chmod +x /usr/local/bin/docker-entrypoint.sh

COPY federation-check.py /usr/local/bin/federation-check.py
RUN chmod +x /usr/local/bin/federation-check.py

VOLUME ["/home/bitcoin/.bitcoin"]

# signet RPC: 38332, signet P2P: 38333
# mainnet RPC: 8332, mainnet P2P: 8333
EXPOSE 38332 38333 8332 8333 28332

USER bitcoin

ENTRYPOINT ["docker-entrypoint.sh"]
CMD ["bitcoind"]
