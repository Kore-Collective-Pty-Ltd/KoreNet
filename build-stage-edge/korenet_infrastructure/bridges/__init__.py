"""Sovereign bridge-deployment orchestrators.

Real mainnet deploy of the PR-8 lock/mint bridge contracts across every
target EVM chain (plus TRON when enabled), gated by the universal mTLS
sovereign authority assertion, provisioning KoreSafe deployer wallets on
demand, emitting LICK-signed evidence for each chain.

NOTE on lazy loading: the lock/mint and mainnet-deploy orchestrators carry a
hard ``web3`` + ``eth_account`` dependency (EVM signing/RPC). Those EVM bridge
phases are invoked on demand, never on the hot API request path, yet importing
this package eagerly forced ``web3`` to load at API boot — turning any web3
import/runtime issue into a full sovereign-API crash-loop. We therefore expose
the orchestrators via PEP 562 module ``__getattr__`` lazy loading: the symbols
remain fully importable and functional (no stubs), but ``web3`` is only loaded
when a caller actually accesses an EVM bridge orchestrator. Sibling subpackages
(e.g. ``life_bridge``) can be imported without dragging in web3.
"""

from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:  # import only for type checkers, never at runtime
    from .lockmint_genesis_orchestrator import KoreBridgeLockMintPhase
    from .mainnet_deploy_orchestrator import (
        DEFAULT_BRIDGE_CHAINS,
        BridgeDeployError,
        BridgeDeployOrchestrator,
        BridgeDeployResult,
        ChainDeploymentOutcome,
    )

__all__ = [
    "BridgeDeployError",
    "BridgeDeployOrchestrator",
    "BridgeDeployResult",
    "ChainDeploymentOutcome",
    "DEFAULT_BRIDGE_CHAINS",
    "KoreBridgeLockMintPhase",
]

_LAZY_EXPORTS = {
    "KoreBridgeLockMintPhase": ".lockmint_genesis_orchestrator",
    "DEFAULT_BRIDGE_CHAINS": ".mainnet_deploy_orchestrator",
    "BridgeDeployError": ".mainnet_deploy_orchestrator",
    "BridgeDeployOrchestrator": ".mainnet_deploy_orchestrator",
    "BridgeDeployResult": ".mainnet_deploy_orchestrator",
    "ChainDeploymentOutcome": ".mainnet_deploy_orchestrator",
}


def __getattr__(name: str) -> Any:
    """Lazily import EVM bridge orchestrators (web3-dependent) on first access."""
    module_path = _LAZY_EXPORTS.get(name)
    if module_path is None:
        raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
    import importlib

    module = importlib.import_module(module_path, __name__)
    value = getattr(module, name)
    globals()[name] = value  # cache for subsequent lookups
    return value


def __dir__() -> list[str]:
    return sorted(set(globals().keys()) | set(__all__))
