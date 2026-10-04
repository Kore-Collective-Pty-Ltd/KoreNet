"""KoreNet New Monetary Layer (M1 + M2 bi-layer) genesis package.

The orchestrator imports web3 and eth_account, which are heavy and optional
at package import time (e.g. read-only tooling that only consumes the proof
pack JSON should not need them installed). Use lazy attribute access so that
``from korenet_infrastructure import monetary`` never fails even when the
blockchain libraries aren't installed — the ImportError is surfaced only when
the caller actually touches ``MonetaryLayerGenesisOrchestrator`` / ``execute``.
"""

from __future__ import annotations

from typing import Any

__all__ = [
    "IS_REAL_IMPLEMENTATION",
    "MonetaryLayerGenesisOrchestrator",
    "execute",
]


def __getattr__(name: str) -> Any:  # noqa: D401 — package-level lazy load
    if name in __all__:
        from . import monetary_layer_genesis_orchestrator as _m

        return getattr(_m, name)
    raise AttributeError(
        f"module 'korenet_infrastructure.monetary' has no attribute {name!r}"
    )
