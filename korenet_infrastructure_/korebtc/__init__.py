"""
KoreBTC — Sovereign Bitcoin Core fork (signet-based sovereign chain)
====================================================================

A real Bitcoin-Core-derived sovereign UTXO chain whose Proof-of-Work is
gated by a sovereign signet challenge (P2WSH of a LICK-anchored federation
quorum). Coins are real satoshis mined by the federation and bridged into
the KoreChain EVM as ERC-20 ``wKoreBTC`` via :mod:`KoreBTCBridge`.

Design choice
-------------
We use Bitcoin Core's stock ``-signet`` facility with a custom
``-signetchallenge`` rather than forking the C++ source.  Signet is the
upstream Bitcoin path for *sovereign* chains — all PoW, all UTXO semantics,
all RPC are real, but block production is gated by signatures from the
sovereign federation.  This matches how Rootstock/Liquid/Stacks-style
sovereign-BTC chains actually ship.

Genesis is deterministic in ``f(signet_challenge)``; once the federation
quorum is fixed, the genesis hash is reproducible on every operator's node.
"""

from .korebtc_genesis_orchestrator import (  # noqa: F401
    IS_REAL_IMPLEMENTATION,
    VERSION,
    KoreBTCGenesisOrchestrator,
    KoreBTCGenesisProof,
    execute,
)

__all__ = [
    "IS_REAL_IMPLEMENTATION",
    "VERSION",
    "KoreBTCGenesisOrchestrator",
    "KoreBTCGenesisProof",
    "execute",
]
