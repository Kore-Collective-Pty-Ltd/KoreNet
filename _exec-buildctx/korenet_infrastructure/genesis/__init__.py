"""
KoreNet Genesis Transaction
The first complete payment lifecycle demonstrating all system capabilities.
"""

from importlib import import_module

_LAZY_IMPORTS = {
    "GenesisTransactionExecutor": "genesis_executor",
    "Genesias07Orchestrator": "genesias07_orchestrator",
    "Genesias07Error": "genesias07_orchestrator",
    "GenesisMode": "master_genesis_orchestrator",
    "MasterGenesisOrchestrator": "master_genesis_orchestrator",
    "PhaseResult": "master_genesis_orchestrator",
    "PhaseStatus": "master_genesis_orchestrator",
    "RealGenesisTransactionExecutor": "real_genesis_executor",
    "SettlementPackGenerator": "settlement_pack_generator",
}


def __getattr__(name: str):
    if name not in _LAZY_IMPORTS:
        raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
    value = getattr(import_module(f".{_LAZY_IMPORTS[name]}", __name__), name)
    globals()[name] = value
    return value

__all__ = [
    "Genesias07Error",
    "Genesias07Orchestrator",
    "GenesisMode",
    "GenesisTransactionExecutor",
    "MasterGenesisOrchestrator",
    "PhaseResult",
    "PhaseStatus",
    "RealGenesisTransactionExecutor",
    "SettlementPackGenerator",
]
