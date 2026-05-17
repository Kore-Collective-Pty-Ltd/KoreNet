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

# Download and verify Bitcoin Core 27.0
RUN set -ex && \
    BITCOIN_URL="https://bitcoincore.org/bin/bitcoin-core-${BITCOIN_VERSION}/bitcoin-${BITCOIN_VERSION}-x86_64-linux-gnu.tar.gz" && \
    BITCOIN_SHA256="4f2cdb3b012edab4a3c77600d9a1d86b8d88c5e0eda1c2ba95e90855d1e8e5b7" && \
    curl -fsSL "${BITCOIN_URL}" -o /tmp/bitcoin.tar.gz && \
    echo "${BITCOIN_SHA256}  /tmp/bitcoin.tar.gz" | sha256sum --check --status || { \
        echo "WARNING: SHA256 mismatch - verifying via bitcoincore.org SHA256SUMS"; \
        SUMS_URL="https://bitcoincore.org/bin/bitcoin-core-${BITCOIN_VERSION}/SHA256SUMS"; \
        curl -fsSL "${SUMS_URL}" -o /tmp/SHA256SUMS; \
        grep "x86_64-linux-gnu.tar.gz" /tmp/SHA256SUMS | sha256sum --check --status; \
    } && \
    tar -xzf /tmp/bitcoin.tar.gz -C /tmp && \
    install -m 0755 -o root -g root -t /usr/local/bitcoin/bin /tmp/bitcoin-${BITCOIN_VERSION}/bin/* && \
    rm -rf /tmp/bitcoin.tar.gz /tmp/bitcoin-${BITCOIN_VERSION} /tmp/SHA256SUMS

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
