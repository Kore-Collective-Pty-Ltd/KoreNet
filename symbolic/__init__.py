"""
SYMBOLIC Global Singulation System
Advanced Kore Ecosystem Integration

Creator: Livinci Codex & General Benjii
Version: 2.1.0
"""

__version__ = "2.1.0"
__author__ = "Livinci Codex & General Benjii"
__description__ = "SYMBOLIC Global Singulation System for Kore Ecosystem"

__all__ = [
    "SymbolicGlobalSystem",
]


def __getattr__(name: str):
    # Lazy import: ``import symbolic.vault.korevault_integration`` must not pull
    # the entire ecosystem (blockchain/id/nation/now/safe integrations and
    # their heavy third-party deps). ``from symbolic import SymbolicGlobalSystem``
    # keeps working unchanged.
    if name == "SymbolicGlobalSystem":
        from .symbolic_global_system import SymbolicGlobalSystem

        return SymbolicGlobalSystem
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
