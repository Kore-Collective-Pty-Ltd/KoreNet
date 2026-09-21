# KoreBTC signet miner: Bitcoin Core's contrib/signet/miner plus the test_framework
# modules it imports. The node image ships bitcoin-util but no Python, so signet
# block signing cannot run there.
FROM python:3.12-slim

ARG BITCOIN_VERSION=27.0
ENV PYTHONPATH=/opt/korebtc/lib
ENV PATH="/opt/korebtc/bin:${PATH}"

RUN apt-get update && apt-get install -y --no-install-recommends \
        ca-certificates curl \
    && rm -rf /var/lib/apt/lists/*

# Both tarballs are checked against the upstream SHA256SUMS manifest.
RUN set -eux; \
    base="https://bitcoincore.org/bin/bitcoin-core-${BITCOIN_VERSION}"; \
    bin="bitcoin-${BITCOIN_VERSION}-x86_64-linux-gnu.tar.gz"; \
    src="bitcoin-${BITCOIN_VERSION}.tar.gz"; \
    cd /tmp; \
    curl -fsSL "${base}/${bin}" -o "${bin}"; \
    curl -fsSL "${base}/${src}" -o "${src}"; \
    curl -fsSL "${base}/SHA256SUMS" -o SHA256SUMS; \
    grep -E "  (${bin}|${src})$" SHA256SUMS > SHA256SUMS.selected; \
    test "$(wc -l < SHA256SUMS.selected)" = "2"; \
    sha256sum --check --status SHA256SUMS.selected; \
    mkdir -p /opt/korebtc/bin /opt/korebtc/lib; \
    tar -xzf "${bin}"; \
    cp "bitcoin-${BITCOIN_VERSION}/bin/bitcoin-cli" "bitcoin-${BITCOIN_VERSION}/bin/bitcoin-util" /opt/korebtc/bin/; \
    tar -xzf "${src}"; \
    cp "bitcoin-${BITCOIN_VERSION}/contrib/signet/miner" /opt/korebtc/bin/signet-miner; \
    chmod +x /opt/korebtc/bin/signet-miner; \
    cp -r "bitcoin-${BITCOIN_VERSION}/test/functional/test_framework" /opt/korebtc/lib/; \
    rm -rf /tmp/*

# Fail the build rather than the deploy if the miner cannot resolve its imports.
RUN python3 -c "import sys; sys.path.insert(0,'/opt/korebtc/lib'); import test_framework.messages, test_framework.psbt, test_framework.blocktools; print('test_framework OK')" \
    && bitcoin-util -version | head -1 \
    && bitcoin-cli -version | head -1

COPY mine-entrypoint.sh /usr/local/bin/mine-entrypoint.sh
RUN chmod +x /usr/local/bin/mine-entrypoint.sh

ENTRYPOINT ["/usr/local/bin/mine-entrypoint.sh"]
