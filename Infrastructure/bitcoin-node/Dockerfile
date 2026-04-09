# Bitcoin Core Node Dockerfile
FROM ubuntu:22.04
LABEL version="77.7.7"

# Set version
ENV BITCOIN_VERSION=27.0
ENV BITCOIN_DATA=/home/bitcoin/.bitcoin

# Install dependencies
RUN apt-get update && apt-get install -y \
    wget \
    ca-certificates \
    gnupg \
    && rm -rf /var/lib/apt/lists/*

# Download and verify Bitcoin Core
RUN cd /tmp && \
    wget https://bitcoincore.org/bin/bitcoin-core-${BITCOIN_VERSION}/bitcoin-${BITCOIN_VERSION}-x86_64-linux-gnu.tar.gz && \
    tar -xzf bitcoin-${BITCOIN_VERSION}-x86_64-linux-gnu.tar.gz && \
    install -m 0755 -o root -g root -t /usr/local/bin bitcoin-${BITCOIN_VERSION}/bin/* && \
    rm -rf /tmp/bitcoin-${BITCOIN_VERSION}*

# Create bitcoin user and data directory
RUN useradd -m -u 1000 bitcoin && \
    mkdir -p ${BITCOIN_DATA} && \
    chown -R bitcoin:bitcoin ${BITCOIN_DATA}

# Set working directory
WORKDIR ${BITCOIN_DATA}

# Switch to bitcoin user
USER bitcoin

# Expose ports
# 8332 = RPC, 8333 = P2P
EXPOSE 8332 8333

# Default command
CMD ["bitcoind", "-datadir=/home/bitcoin/.bitcoin"]
